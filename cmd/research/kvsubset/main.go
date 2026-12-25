// Research tool for the "warm budget": keep the KV cache of selected document chunks, drop the rest.
//
// The server reads the whole document once (document + question). The state is saved to a slot file.
// For every budget the state is restored and the same slot is asked with a prompt that holds only the
// best chunks (same chunks as cmd/bench/promptcompress embedding-bN) and the question, with
// n_cache_reuse: the server shifts the KV of those chunks into place and drops the others, so no
// document token is read again and the thinking runs on a short context whose KV was computed inside
// the full document. Budget 0 keeps the question alone.
//
//	go run ./cmd/research/kvsubset -budgets 3000,2000,1000,0
//
// Output: output/<name>/kv-b<budget>/think/<task>.jsonl, same row fields as the benchmarks.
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
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/output"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/promptcompress"
)

var url = flag.String("url", "http://localhost:8101", "llama-server base URL")

// Row is one question at one budget.
type Row struct {
	dataset.Example
	Tag              string  `json:"tag"`
	Think            bool    `json:"think"`
	Score            float64 `json:"score"`
	Error            string  `json:"error,omitempty"`
	Note             string  `json:"note,omitempty"`
	Content          string  `json:"content"`
	Reasoning        string  `json:"reasoning"`
	FinishReason     string  `json:"finish_reason"`
	PromptTokens     int     `json:"prompt_tokens"`
	CompletionTokens int     `json:"completion_tokens"`
	ReasoningTokens  int     `json:"reasoning_tokens"`
	Evaluated        int     `json:"evaluated_tokens"` // prompt tokens the server had to compute for this request
	ReadTokens       int     `json:"read_tokens"`      // prompt tokens of the one-off read of the whole document
	ReadSeconds      float64 `json:"read_s"`
	SaveSeconds      float64 `json:"save_s"`
	RestoreSeconds   float64 `json:"restore_s"`
	PromptSeconds    float64 `json:"prompt_s"`
	PredictSeconds   float64 `json:"predict_s"`
	TokensPerSecond  float64 `json:"tokens_per_s"`
	Latency          float64 `json:"latency_s"`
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
	Predicted int    `json:"tokens_predicted"`
	StopType  string `json:"stop_type"`
	Timings   struct {
		PromptN     int     `json:"prompt_n"`
		PromptMS    float64 `json:"prompt_ms"`
		PredictedMS float64 `json:"predicted_ms"`
		PerSecond   float64 `json:"predicted_per_second"`
	} `json:"timings"`
}

func question(e dataset.Example) string {
	_, q, _ := strings.Cut(e.Prompt, "Question: ")
	return strings.TrimSuffix(q, "\nAnswer:")
}

func main() {
	embed := flag.String("embed-url", "http://localhost:8103", "embedding server")
	name := flag.String("name", "explore/reread", "output folder under output/")
	part := flag.String("part", "seen", "seen = first 100 questions per task (seed 1), held = the rest")
	tasks := flag.String("tasks", "longbench-hotpotqa,longbench-2wikimqa,longbench-musique", "comma-separated tasks")
	list := flag.String("budgets", "3000,2000,1000,0", "token budgets of kept document chunks")
	workers := flag.Int("workers", 12, "concurrent questions = slots used (slot ids 0..workers-1)")
	limit := flag.Int("limit", 0, "questions per task (0 = all of the part)")
	maxTokens := flag.Int("max-tokens", 4096, "generation limit, thinking included")
	flag.Parse()
	ctx := context.Background()
	var budgets []int
	for _, b := range strings.Split(*list, ",") {
		n, err := strconv.Atoi(b)
		if err != nil {
			log.Fatal(err)
		}
		budgets = append(budgets, n)
	}
	const charsPerToken = 4.4 // as in cmd/bench/promptcompress
	pre := tokenize(ctx, "<|im_start|>user\n")

	for _, task := range strings.Split(*tasks, ",") {
		all, err := dataset.Load(task)
		if err != nil {
			log.Fatal(err)
		}
		all = dataset.Sample(all, 0, 1)
		examples := all[:100]
		if *part == "held" {
			examples = all[100:]
		}
		if *limit > 0 {
			examples = examples[:min(*limit, len(examples))]
		}
		rows := make([][]Row, len(examples))
		jobs := make(chan int)
		var wg sync.WaitGroup
		start := time.Now()
		for slot := range *workers {
			wg.Add(1)
			go func() {
				defer wg.Done()
				for i := range jobs {
					rows[i] = ask(ctx, examples[i], slot, *embed, pre, budgets, charsPerToken, *maxTokens)
				}
			}()
		}
		for i := range examples {
			jobs <- i
		}
		close(jobs)
		wg.Wait()
		for b, budget := range budgets {
			var out []Row
			score, think, prompt, evaluated, errors := 0.0, 0, 0, 0, 0
			for _, rs := range rows {
				r := rs[b]
				out = append(out, r)
				score, think, prompt, evaluated = score+r.Score, think+r.ReasoningTokens, prompt+r.PromptTokens, evaluated+r.Evaluated
				if r.Error != "" {
					errors++
				}
			}
			n := float64(len(out))
			tag := fmt.Sprintf("kv-b%d", budget)
			fmt.Printf("%-10s %-22s n=%d score=%.3f prompt=%.0f evaluated=%.0f reasoning=%.0f errors=%d (%.0fs for all budgets)\n",
				tag, task, len(out), score/n, float64(prompt)/n, float64(evaluated)/n, float64(think)/n, errors, time.Since(start).Seconds())
			if err := output.JSONL(fmt.Sprintf("output/%s/%s/think/%s.jsonl", *name, tag, task), out); err != nil {
				log.Fatal(err)
			}
		}
	}
}

// reuse is the shortest run of tokens the server may take over from the cache (n_cache_reuse).
const reuse = 16

// ask reads the document of one question once in the given slot and answers it at every budget.
func ask(ctx context.Context, e dataset.Example, slot int, embed string, pre []int, budgets []int, charsPerToken float64, maxTokens int) []Row {
	out := make([]Row, len(budgets))
	fail := func(err error) []Row {
		for i, b := range budgets {
			out[i] = Row{Example: e, Tag: fmt.Sprintf("kv-b%d", b), Think: true, Error: err.Error()}
		}
		return out
	}
	chunks := promptcompress.Chunks(e.Context, 100)
	scores, err := promptcompress.ScoreEmbedding(ctx, embed, question(e), chunks)
	if err != nil {
		return fail(err)
	}
	// token ids of every piece, so that the short prompt is made of exact token runs of the long one
	pieces := make([][]int, len(chunks))
	for i, c := range chunks {
		pieces[i] = tokenize(ctx, c+"\n")
	}
	suffix := tokenize(ctx, "\n"+e.Prompt+"<|im_end|>\n<|im_start|>assistant\n<think>\n")
	build := func(keep []bool) []int {
		p := append([]int(nil), pre...)
		for i, t := range pieces {
			if keep == nil || keep[i] {
				p = append(p, t...)
			}
		}
		return append(p, suffix...)
	}
	file := fmt.Sprintf("kvsubset-%d.bin", slot)

	// 1. read the whole document once and store the state
	var read completion
	t0 := time.Now()
	full := build(nil)
	if err := post(ctx, "/completion", map[string]any{"prompt": full, "n_predict": 1, "temperature": 0, "cache_prompt": true, "id_slot": slot}, &read); err != nil {
		return fail(err)
	}
	readS := time.Since(t0).Seconds()
	var saved struct {
		Timings struct {
			MS float64 `json:"save_ms"`
		} `json:"timings"`
	}
	if err := post(ctx, fmt.Sprintf("/slots/%d?action=save", slot), map[string]any{"filename": file}, &saved); err != nil {
		return fail(err)
	}

	// 2. every budget: restore the document state, keep the KV of the chosen chunks, think
	for b, budget := range budgets {
		r := Row{Example: e, Tag: fmt.Sprintf("kv-b%d", budget), Think: true, ReadTokens: len(full), ReadSeconds: readS, SaveSeconds: saved.Timings.MS / 1000}
		var restored struct {
			Timings struct {
				MS float64 `json:"restore_ms"`
			} `json:"timings"`
		}
		if err := post(ctx, fmt.Sprintf("/slots/%d?action=restore", slot), map[string]any{"filename": file}, &restored); err != nil {
			r.Error = err.Error()
			out[b] = r
			continue
		}
		r.RestoreSeconds = restored.Timings.MS / 1000
		keep := promptcompress.Kept(chunks, scores, int(float64(budget)*charsPerToken))
		// The server reuses only runs of at least reuse tokens and searches forward, so one shorter run of kept
		// chunks would block everything after it: drop such runs (a title line or a blank line).
		for i := 0; i < len(keep); {
			if !keep[i] {
				i++
				continue
			}
			j, n := i, 0
			for ; j < len(keep) && keep[j]; j++ {
				n += len(pieces[j])
			}
			if n < reuse {
				for k := i; k < j; k++ {
					keep[k] = false
				}
			}
			i = j
		}
		prompt := build(keep)
		var res completion
		t1 := time.Now()
		err := post(ctx, "/completion", map[string]any{"prompt": prompt, "n_predict": maxTokens, "cache_prompt": true, "id_slot": slot,
			"n_cache_reuse": reuse, "temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 0}, &res)
		r.Latency = time.Since(t1).Seconds()
		if err != nil {
			r.Error = err.Error()
			out[b] = r
			continue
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
		r.Note = fmt.Sprintf("budget=%d chunks=%d", budget, len(chunks))
		out[b] = r
	}
	return out
}
