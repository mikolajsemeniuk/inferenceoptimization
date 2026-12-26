// Research tool for "slot forking": many questions about one document share one copy of its KV cache.
//
// Questions are grouped by document. All questions of a document arrive together (a burst), documents
// one after another. Two arms, same prompts (token arrays), same sampling:
//
//	separate: every question goes to its own slot, which reads its own copy of the document (today's behaviour)
//	fork:     one primer request reads the document once with n_cmpl = number of questions, so that many
//	          slots point at the same cells; the questions then go to those slots and compute only their tail
//
//	select:   every question gets its own slot and only the passages retrieved for it (token budget, as
//	          cmd/bench/promptcompress embedding-bN); nothing can be shared or cached between questions
//	union:    fork on the union of the passages retrieved for all questions of the burst
//
// The fork and union arms need a server whose child slots keep their prompt after an n_cmpl request
// (one condition removed in tools/server/server-context.cpp so that a released child slot does not clear its
// prompt; the test Dockerfile is in the git history of branch research under scratch/explore/fork/). On a stock
// server the children read the document again.
//
//	go run ./cmd/research/fork -arm fork -label fork-rows
//
// Output: output/<name>/<label>/think/<task>.jsonl, same row fields as the benchmarks.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"strings"
	"sync"
	"time"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/output"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/promptcompress"
)

var (
	url    = flag.String("url", "http://localhost:8101", "llama-server base URL")
	embed  = flag.String("embed-url", "http://localhost:8103", "embedding server (select and union arms)")
	budget = flag.Int("budget", 3000, "tokens of retrieved passages per question (select and union arms)")
)

const charsPerToken = 4.4 // as in cmd/bench/promptcompress

// retrieve marks the chunks of the document that the budget keeps for one question.
func retrieve(ctx context.Context, e dataset.Example, chunks []string) []bool {
	_, q, _ := strings.Cut(e.Prompt, "Question: ")
	scores, err := promptcompress.ScoreEmbedding(ctx, *embed, strings.TrimSuffix(q, "\nAnswer:"), chunks)
	if err != nil {
		log.Fatal(err)
	}
	return promptcompress.Kept(chunks, scores, int(float64(*budget)*charsPerToken))
}

func join(chunks []string, keep []bool) string {
	var out []string
	for i, c := range chunks {
		if keep[i] {
			out = append(out, c)
		}
	}
	return strings.Join(out, "\n")
}

// Row is one question.
type Row struct {
	dataset.Example
	Tag              string  `json:"tag"`
	Think            bool    `json:"think"`
	Score            float64 `json:"score"`
	Error            string  `json:"error,omitempty"`
	Content          string  `json:"content"`
	Reasoning        string  `json:"reasoning"`
	FinishReason     string  `json:"finish_reason"`
	PromptTokens     int     `json:"prompt_tokens"`
	CompletionTokens int     `json:"completion_tokens"`
	ReasoningTokens  int     `json:"reasoning_tokens"`
	Evaluated        int     `json:"evaluated_tokens"` // prompt tokens the server had to compute for this request
	Doc              int     `json:"doc"`              // index of the document inside the task
	DocQuestions     int     `json:"doc_questions"`    // questions that share this document
	Slot             int     `json:"slot"`
	PrimerSeconds    float64 `json:"primer_s"`   // fork: the one read of the document
	DocSeconds       float64 `json:"doc_wall_s"` // wall time of the whole document: primer + all its questions
	PromptSeconds    float64 `json:"prompt_s"`
	PredictSeconds   float64 `json:"predict_s"`
	TokensPerSecond  float64 `json:"tokens_per_s"`
	Latency          float64 `json:"latency_s"` // from the arrival of the burst to the end of this answer
}

func post(ctx context.Context, path string, body, out any) error {
	b, err := json.Marshal(body)
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, *url+path, bytes.NewReader(b))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		msg, _ := io.ReadAll(res.Body)
		return fmt.Errorf("%s: %s: %s", path, res.Status, msg)
	}
	return json.NewDecoder(res.Body).Decode(out)
}

func tokenize(ctx context.Context, text string) []int {
	var out struct {
		Tokens []int `json:"tokens"`
	}
	if err := post(ctx, "/tokenize", map[string]any{"content": text, "parse_special": true}, &out); err != nil {
		log.Fatal(err)
	}
	return out.Tokens
}

type completion struct {
	Content   string `json:"content"`
	Slot      int    `json:"id_slot"`
	Predicted int    `json:"tokens_predicted"`
	StopType  string `json:"stop_type"`
	Timings   struct {
		PromptN     int     `json:"prompt_n"`
		PromptMS    float64 `json:"prompt_ms"`
		PredictedMS float64 `json:"predicted_ms"`
		PerSecond   float64 `json:"predicted_per_second"`
	} `json:"timings"`
}

func main() {
	name := flag.String("name", "explore/fork", "output folder under output/")
	tasks := flag.String("tasks", "longbench-narrativeqa,longbench-qmsum", "comma-separated tasks with several questions per document")
	arm := flag.String("arm", "separate", "separate | fork | select | union")
	label := flag.String("label", "", "output tag (default: the arm)")
	slots := flag.Int("slots", 12, "server slots; a document with more questions is served in waves")
	limit := flag.Int("limit", 0, "documents per task (0 = all)")
	maxTokens := flag.Int("max-tokens", 4096, "generation limit, thinking included")
	flag.Parse()
	ctx := context.Background()
	if *label == "" {
		*label = *arm
	}
	pre := tokenize(ctx, "<|im_start|>user\n")

	for _, task := range strings.Split(*tasks, ",") {
		examples, err := dataset.Load(task)
		if err != nil {
			log.Fatal(err)
		}
		// documents in order of first appearance
		index := map[string]int{}
		var docs [][]dataset.Example
		for _, e := range examples {
			i, ok := index[e.Context]
			if !ok {
				i = len(docs)
				index[e.Context] = i
				docs = append(docs, nil)
			}
			docs[i] = append(docs[i], e)
		}
		if *limit > 0 {
			docs = docs[:min(*limit, len(docs))]
		}
		var out []Row
		start := time.Now()
		for d, questions := range docs {
			out = append(out, document(ctx, d, questions, pre, *arm, *label, *slots, *maxTokens)...)
		}
		score, think, evaluated, errors := 0.0, 0, 0, 0
		for _, r := range out {
			score, think, evaluated = score+r.Score, think+r.ReasoningTokens, evaluated+r.Evaluated
			if r.Error != "" {
				errors++
			}
		}
		n := float64(len(out))
		fmt.Printf("%-12s %-22s docs=%d n=%d score=%.3f evaluated=%.0f reasoning=%.0f errors=%d wall=%.0fs\n",
			*label, task, len(docs), len(out), score/n, float64(evaluated)/n, float64(think)/n, errors, time.Since(start).Seconds())
		if err := output.JSONL(fmt.Sprintf("output/%s/%s/think/%s.jsonl", *name, *label, task), out); err != nil {
			log.Fatal(err)
		}
	}
}

// document serves all questions of one document as a burst and returns their rows.
func document(ctx context.Context, d int, questions []dataset.Example, pre []int, arm, label string, slots, maxTokens int) []Row {
	start := time.Now() // the burst arrives: retrieval, when an arm needs it, is part of the wall time
	text := questions[0].Context
	chunks := promptcompress.Chunks(text, 100)
	prefixes := make([][]int, len(questions)) // select: a private prompt head per question
	if arm == "select" || arm == "union" {
		keeps := make([][]bool, len(questions))
		var wg sync.WaitGroup
		for i, e := range questions {
			wg.Add(1)
			go func() {
				defer wg.Done()
				keeps[i] = retrieve(ctx, e, chunks)
			}()
		}
		wg.Wait()
		all := make([]bool, len(chunks))
		for i, keep := range keeps {
			for c, k := range keep {
				all[c] = all[c] || k
			}
			if arm == "select" {
				prefixes[i] = append(append([]int(nil), pre...), tokenize(ctx, join(chunks, keep)+"\n\n")...)
			}
		}
		text = join(chunks, all)
	}
	prefix := append(append([]int(nil), pre...), tokenize(ctx, text+"\n\n")...)
	rows := make([]Row, len(questions))
	ids := make([]int, slots)
	for i := range ids {
		ids[i] = i
	}
	primer := 0.0
	if arm == "fork" || arm == "union" {
		t0 := time.Now()
		// leftovers of the previous document would stay in the pool and be read by the dense attention path
		for i := range slots {
			var ignore any
			if err := post(ctx, fmt.Sprintf("/slots/%d?action=erase", i), map[string]any{}, &ignore); err != nil {
				log.Fatal(err)
			}
		}
		n := min(slots, len(questions))
		var raw json.RawMessage
		if err := post(ctx, "/completion", map[string]any{"prompt": prefix, "n_predict": 1, "temperature": 0, "cache_prompt": true, "id_slot": 0, "n_cmpl": n}, &raw); err != nil {
			log.Fatal(err)
		}
		var many []completion
		if json.Unmarshal(raw, &many) != nil {
			var one completion
			if err := json.Unmarshal(raw, &one); err != nil {
				log.Fatal(err)
			}
			many = []completion{one}
		}
		ids = ids[:0]
		for _, c := range many {
			ids = append(ids, c.Slot)
		}
		primer = time.Since(t0).Seconds()
	}
	// waves of at most len(ids) questions; slot ids[i] serves question i of the wave
	for w := 0; w < len(questions); w += len(ids) {
		var wg sync.WaitGroup
		for i := w; i < min(w+len(ids), len(questions)); i++ {
			wg.Add(1)
			go func() {
				defer wg.Done()
				p := prefix
				if arm == "select" {
					p = prefixes[i]
				}
				rows[i] = ask(ctx, questions[i], p, ids[i-w], i, maxTokens, start)
			}()
		}
		wg.Wait()
	}
	wall := time.Since(start).Seconds()
	for i := range rows {
		rows[i].Tag, rows[i].Doc, rows[i].DocQuestions, rows[i].PrimerSeconds, rows[i].DocSeconds = label, d, len(questions), primer, wall
	}
	return rows
}

func ask(ctx context.Context, e dataset.Example, prefix []int, slot, seed, maxTokens int, start time.Time) Row {
	r := Row{Example: e, Think: true, Slot: slot}
	prompt := append(append([]int(nil), prefix...), tokenize(ctx, e.Prompt+"<|im_end|>\n<|im_start|>assistant\n<think>\n")...)
	var res completion
	err := post(ctx, "/completion", map[string]any{"prompt": prompt, "n_predict": maxTokens, "cache_prompt": true, "id_slot": slot,
		"temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": seed}, &res)
	r.Latency = time.Since(start).Seconds()
	if err != nil {
		r.Error = err.Error()
		return r
	}
	thinking, answer, closed := strings.Cut(res.Content, "</think>")
	r.Reasoning, r.Content = strings.TrimSpace(thinking), strings.TrimSpace(answer)
	r.ReasoningTokens = len(tokenize(ctx, r.Reasoning))
	r.PromptTokens, r.CompletionTokens, r.Evaluated = len(prompt), res.Predicted, res.Timings.PromptN
	r.PromptSeconds, r.PredictSeconds, r.TokensPerSecond = res.Timings.PromptMS/1000, res.Timings.PredictedMS/1000, res.Timings.PerSecond
	r.FinishReason = "stop"
	if res.StopType == "limit" {
		r.FinishReason = "length"
	}
	if closed {
		r.Score = dataset.Grade(e, r.Content)
	}
	return r
}
