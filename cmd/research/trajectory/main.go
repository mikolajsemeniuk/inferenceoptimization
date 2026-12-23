// Exploration data on top of output/votedata (see changelog.md): what happens when the thinking
// block of a reasoning model is cut, continued or started for it. All steps use the raw /completion
// endpoint, so the thinking block can be written by us instead of by the model. Every step is
// resumable; rows are appended to output/explore/trajectory/<task>/<step>.jsonl as they arrive.
//
//	-step probe     forced answer: the recorded thinking of a run is cut after N tokens, the block is
//	                closed and the model must answer (greedy). One row per (run, cut).
//	-step continue  recorded runs that hit the 8192-token limit think on, up to 16384 tokens in total.
//	-step prefill   a new thinking run whose thinking block starts with text we supply (-name):
//	                plain (nothing: control for the raw endpoint), review (the no-thinking answer of
//	                the same variant as a draft to check), guess (only its final answer), brief
//	                (an instruction to itself to be short).
//	-step adjudicate  variants whose cheap no-thinking answers disagree are asked again with those answers
//	                on the table (-name shortlist: other options removed; hint: candidates listed),
//	                with thinking (limit 16384) or without (-mode).
//	-step window    plain thinking runs on a server started with a small context per slot and
//	                --context-shift: when the slot is full the older half of the thinking is dropped,
//	                the question is kept (n_keep). -name labels the server setting, e.g. w2048.
//	-step deep      decoding speed with long contexts: -workers truncated runs (8192 thinking tokens
//	                each) are continued for 384 tokens at once. -name labels the server setting.
//	-step scale     throughput of -workers concurrent thinking streams (server restarted per setting).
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
	"os"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/llm"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/run"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/votecache"
)

var (
	url      = flag.String("url", "http://localhost:8101", "llama-server base URL")
	step     = flag.String("step", "", "probe | continue | prefill | adjudicate | window | deep | scale")
	mode     = flag.String("mode", "think", "adjudicate: think | nothink")
	tasks    = flag.String("tasks", "gsmsym,mmlupro", "comma-separated tasks")
	seeds    = flag.String("seeds", "1", "comma-separated seeds of the recorded thinking runs (probe, continue) or of the new runs (prefill)")
	cuts     = flag.String("cuts", "250,500,1000,2000,4000", "probe: thinking tokens kept before the forced answer; the whole trace is always probed too")
	name     = flag.String("name", "plain", "prefill: plain | review | guess | brief; adjudicate: shortlist | hint")
	phrasing = flag.Int("phrasing", 0, "prefill: only variants with this phrasing (-1 = all)")
	limit    = flag.Int("limit", 0, "use only the first N variants / runs (0 = all)")
	workers  = flag.Int("workers", 16, "concurrent requests")
	maxTok   = flag.Int("max-tokens", 8192, "generation limit of a thinking run (prefill, continue)")
	ansTok   = flag.Int("answer-tokens", 1024, "probe: generation limit of the forced answer")
)

func dir(task string) string { return "output/explore/trajectory/" + task + "/" }

type appender struct {
	mu sync.Mutex
	f  *os.File
}

func open(path string) *appender {
	if err := os.MkdirAll(path[:strings.LastIndex(path, "/")], 0o755); err != nil {
		log.Fatal(err)
	}
	f, err := os.OpenFile(path, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		log.Fatal(err)
	}
	return &appender{f: f}
}

func (a *appender) write(v any) {
	b, err := json.Marshal(v)
	if err != nil {
		log.Fatal(err)
	}
	a.mu.Lock()
	defer a.mu.Unlock()
	if _, err := a.f.Write(append(b, '\n')); err != nil {
		log.Fatal(err)
	}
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

func tokenize(ctx context.Context, text string) ([]int, error) {
	var out struct {
		Tokens []int `json:"tokens"`
	}
	err := post(ctx, "/tokenize", map[string]any{"content": text}, &out)
	return out.Tokens, err
}

func detokenize(ctx context.Context, tokens []int) (string, error) {
	var out struct {
		Content string `json:"content"`
	}
	err := post(ctx, "/detokenize", map[string]any{"tokens": tokens}, &out)
	return out.Content, err
}

// opening is the prompt up to and including the opened thinking block of the assistant turn.
func opening(ctx context.Context, question string) (string, error) {
	var out struct {
		Prompt string `json:"prompt"`
	}
	if err := post(ctx, "/apply-template", map[string]any{"messages": llm.User(question)}, &out); err != nil {
		return "", err
	}
	if !strings.HasSuffix(out.Prompt, "<|im_start|>assistant\n") {
		return "", fmt.Errorf("unexpected template ending: %q", out.Prompt[max(0, len(out.Prompt)-60):])
	}
	return out.Prompt + "<think>\n", nil
}

// Completion is what /completion reports for one raw request.
type Completion struct {
	Content   string             `json:"content"`
	Predicted int                `json:"tokens_predicted"`
	Evaluated int                `json:"tokens_evaluated"`
	Cached    int                `json:"tokens_cached"`
	StopType  string             `json:"stop_type"` // eos | limit | word
	Probs     []llm.TokenLogprob `json:"completion_probabilities,omitempty"`
	Timings   struct {
		PromptMS    float64 `json:"prompt_ms"`
		PredictedMS float64 `json:"predicted_ms"`
		PerSecond   float64 `json:"predicted_per_second"`
	} `json:"timings"`
	Latency float64 `json:"latency_s"`
}

func complete(ctx context.Context, prompt string, n, seed int, sample bool, probs int) (Completion, error) {
	body := map[string]any{"prompt": prompt, "n_predict": n, "seed": seed, "stream": false, "cache_prompt": true, "temperature": 0}
	if sample { // the thinking settings of llm.Think(true)
		body["temperature"], body["top_p"], body["top_k"] = 0.6, 0.95, 20
	}
	if probs > 0 {
		body["n_probs"] = probs
	}
	var out Completion
	start := time.Now()
	err := post(ctx, "/completion", body, &out)
	out.Latency = time.Since(start).Seconds()
	return out, err
}

func load(task string) (map[string]votecache.Variant, []votecache.Run) {
	vs, err := dataset.JSONL[votecache.Variant]("output/votedata/" + task + "/variants.jsonl")
	if err != nil {
		log.Fatal(err)
	}
	byID := map[string]votecache.Variant{}
	for _, v := range vs {
		byID[v.ID] = v
	}
	rs, err := dataset.JSONL[votecache.Run]("output/votedata/" + task + "/runs.jsonl")
	if err != nil {
		log.Fatal(err)
	}
	return byID, rs
}

func wanted() map[int]bool {
	out := map[int]bool{}
	for _, s := range strings.Split(*seeds, ",") {
		n, err := strconv.Atoi(s)
		if err != nil {
			log.Fatal(err)
		}
		out[n] = true
	}
	return out
}

func grade(v votecache.Variant, content string) (string, float64) {
	e := dataset.Example{Kind: v.Kind, Answers: v.Answers}
	return dataset.Extract(e, content), dataset.Grade(e, content)
}

// Probe is the forced answer of one recorded thinking run after Cut thinking tokens.
type Probe struct {
	Variant   string  `json:"variant"`
	Seed      int     `json:"seed"`
	Cut       int     `json:"cut"`              // thinking tokens kept
	Full      bool    `json:"full"`             // the whole recorded trace was kept
	RunTokens int     `json:"run_think_tokens"` // thinking tokens of the recorded run
	RunFinish string  `json:"run_finish"`
	RunAnswer string  `json:"run_answer"`
	RunScore  float64 `json:"run_score"`
	Answer    string  `json:"answer"`
	Score     float64 `json:"score"`
	Error     string  `json:"error,omitempty"`
	Completion
}

func probe(ctx context.Context, task string) {
	variants, runs := load(task)
	path := dir(task) + "probe.jsonl"
	done := map[string]bool{}
	if old, err := dataset.JSONL[Probe](path); err == nil {
		for _, p := range old {
			if p.Error == "" {
				done[fmt.Sprint(p.Variant, p.Seed, p.Cut, p.Full)] = true
			}
		}
	}
	var points []int
	for _, s := range strings.Split(*cuts, ",") {
		n, err := strconv.Atoi(s)
		if err != nil {
			log.Fatal(err)
		}
		points = append(points, n)
	}
	seed := wanted()
	var todo []votecache.Run
	for _, r := range runs {
		if r.Mode == "think" && seed[r.Seed] && r.Error == "" && r.Reasoning != "" {
			todo = append(todo, r)
		}
	}
	if *limit > 0 {
		todo = todo[:min(*limit, len(todo))]
	}
	a := open(path)
	// one worker handles all cuts of a run in rising order, so the server can reuse the prompt prefix
	run.Map(todo, *workers, func(_ int, r votecache.Run) struct{} {
		v := variants[r.Variant]
		head, err := opening(ctx, v.Text)
		if err != nil {
			log.Fatal(err)
		}
		tokens, err := tokenize(ctx, r.Reasoning)
		if err != nil {
			log.Fatal(err)
		}
		type cut struct {
			n    int
			full bool
		}
		var list []cut
		for _, n := range points {
			if n < len(tokens) {
				list = append(list, cut{n, false})
			}
		}
		list = append(list, cut{len(tokens), true})
		for _, c := range list {
			if done[fmt.Sprint(r.Variant, r.Seed, c.n, c.full)] {
				continue
			}
			p := Probe{Variant: r.Variant, Seed: r.Seed, Cut: c.n, Full: c.full, RunTokens: len(tokens), RunFinish: r.FinishReason, RunAnswer: r.Answer, RunScore: r.Score}
			text := r.Reasoning
			if !c.full {
				if text, err = detokenize(ctx, tokens[:c.n]); err != nil {
					log.Fatal(err)
				}
			}
			res, err := complete(ctx, head+text+"\n</think>\n\n", *ansTok, r.Seed, false, 5)
			if err != nil {
				p.Error = err.Error()
			} else {
				res.Probs = res.Probs[max(0, len(res.Probs)-12):]
				p.Completion = res
				p.Answer, p.Score = grade(v, res.Content)
			}
			a.write(p)
		}
		return struct{}{}
	})
	fmt.Println(task, "probe: runs", len(todo))
}

// Thought is a thinking run whose thinking block we started (prefill) or extended (continue).
type Thought struct {
	Variant     string  `json:"variant"`
	Name        string  `json:"name"` // prefill name, or "continue"
	Seed        int     `json:"seed"`
	Given       string  `json:"given"`        // text we put into the thinking block
	GivenTokens int     `json:"given_tokens"` // its length
	DraftAnswer string  `json:"draft_answer,omitempty"`
	DraftScore  float64 `json:"draft_score"`
	DraftTokens int     `json:"draft_tokens"` // completion tokens of the no-thinking run used as draft
	Thinking    string  `json:"thinking"`     // thinking the model added
	ThinkTokens int     `json:"think_tokens"`
	Closed      bool    `json:"closed"` // the model closed the thinking block
	Answer      string  `json:"answer"`
	Score       float64 `json:"score"`
	Error       string  `json:"error,omitempty"`
	Completion
}

func think(ctx context.Context, v votecache.Variant, t Thought, budget int) Thought {
	head, err := opening(ctx, v.Text)
	if err != nil {
		log.Fatal(err)
	}
	given, _ := tokenize(ctx, t.Given)
	t.GivenTokens = len(given)
	res, err := complete(ctx, head+t.Given, budget, t.Seed, true, 0)
	if err != nil {
		t.Error = err.Error()
		return t
	}
	t.Completion = res
	thinking, answer, closed := strings.Cut(res.Content, "</think>")
	t.Thinking, t.Closed = strings.TrimSpace(thinking), closed
	added, _ := tokenize(ctx, t.Thinking)
	t.ThinkTokens = len(added)
	t.Completion.Content = strings.TrimSpace(answer)
	if closed {
		t.Answer, t.Score = grade(v, answer)
	}
	return t
}

func given(kind string, draft votecache.Run) string {
	switch kind {
	case "plain":
		return ""
	case "review":
		return "Okay, I already wrote a quick draft solution to this problem without thinking it through:\n\n<draft>\n" + draft.Content +
			"\n</draft>\n\nNow let me verify the draft step by step, looking for mistakes, and fix it if needed.\n"
	case "guess":
		return "Okay, my first instinct is that the answer is " + draft.Answer + ", but I have not verified it. Let me work through the problem to check.\n"
	case "brief":
		return "Okay, I will solve this efficiently: only the necessary steps, and no re-checking of steps that are clearly correct.\n"
	}
	log.Fatalf("unknown prefill %q", kind)
	return ""
}

func prefill(ctx context.Context, task string) {
	variants, runs := load(task)
	drafts := map[string]votecache.Run{} // greedy no-thinking run of every variant
	for _, r := range runs {
		if r.Mode == "nothink0" && r.Error == "" {
			drafts[r.Variant] = r
		}
	}
	path := dir(task) + "prefill.jsonl"
	done := map[string]bool{}
	if old, err := dataset.JSONL[Thought](path); err == nil {
		for _, t := range old {
			if t.Error == "" {
				done[fmt.Sprint(t.Variant, t.Name, t.Seed)] = true
			}
		}
	}
	a := open(path)
	for seed := range wanted() {
		var todo []votecache.Variant
		for _, r := range runs { // keep the order of the recorded runs
			v := variants[r.Variant]
			if r.Mode != "nothink0" || (*phrasing >= 0 && v.Phrasing != *phrasing) || done[fmt.Sprint(v.ID, *name, seed)] {
				continue
			}
			if d, ok := drafts[v.ID]; !ok || d.FinishReason != "stop" || d.Answer == "" {
				continue // no usable draft
			}
			todo = append(todo, v)
		}
		if *limit > 0 {
			todo = todo[:min(*limit, len(todo))]
		}
		score, tokens := 0.0, 0
		var mu sync.Mutex
		run.Map(todo, *workers, func(_ int, v votecache.Variant) struct{} {
			d := drafts[v.ID]
			t := think(ctx, v, Thought{Variant: v.ID, Name: *name, Seed: seed, Given: given(*name, d), DraftAnswer: d.Answer, DraftScore: d.Score, DraftTokens: d.CompletionTokens}, *maxTok)
			a.write(t)
			mu.Lock()
			score, tokens = score+t.Score, tokens+t.Predicted
			mu.Unlock()
			return struct{}{}
		})
		fmt.Printf("%s prefill=%s seed=%d: %d runs, accuracy %.3f, mean generated tokens %.0f\n", task, *name, seed, len(todo), score/float64(max(len(todo), 1)), float64(tokens)/float64(max(len(todo), 1)))
	}
}

func resume(ctx context.Context, task string) {
	variants, runs := load(task)
	path := dir(task) + "continue.jsonl"
	done := map[string]bool{}
	if old, err := dataset.JSONL[Thought](path); err == nil {
		for _, t := range old {
			if t.Error == "" {
				done[fmt.Sprint(t.Variant, t.Seed)] = true
			}
		}
	}
	var todo []votecache.Run
	for _, r := range runs {
		if r.Mode == "think" && r.FinishReason == "length" && r.Error == "" && !done[fmt.Sprint(r.Variant, r.Seed)] {
			todo = append(todo, r)
		}
	}
	if *limit > 0 {
		todo = todo[:min(*limit, len(todo))]
	}
	a := open(path)
	closed, score := 0, 0.0
	var mu sync.Mutex
	run.Map(todo, *workers, func(_ int, r votecache.Run) struct{} {
		t := think(ctx, variants[r.Variant], Thought{Variant: r.Variant, Name: "continue", Seed: r.Seed, Given: r.Reasoning}, *maxTok)
		t.Given = "" // the recorded trace is in votedata
		a.write(t)
		mu.Lock()
		if t.Closed {
			closed++
		}
		score += t.Score
		mu.Unlock()
		return struct{}{}
	})
	fmt.Printf("%s continue: %d truncated runs, %d finished within %d more tokens, %.0f correct\n", task, len(todo), closed, *maxTok, score)
}

// Verdict is the answer to a variant when the cheap candidate answers are shown to the model.
type Verdict struct {
	Variant    string   `json:"variant"`
	Name       string   `json:"name"` // shortlist | hint
	Mode       string   `json:"mode"` // think | nothink
	Seed       int      `json:"seed"`
	Candidates []string `json:"candidates"` // distinct answers of the greedy and the three sampled no-thinking runs
	GoldIn     bool     `json:"gold_in"`    // a candidate is correct
	Answer     string   `json:"answer"`
	Score      float64  `json:"score"`
	Error      string   `json:"error,omitempty"`
	llm.Response
}

// tabled rewrites a request so that the candidate answers are on the table; ok is false when it cannot.
func tabled(v votecache.Variant, kind string, candidates []string) (string, bool) {
	cut := strings.LastIndex(v.Text, "\n\n")
	if cut < 0 {
		return "", false
	}
	body, suffix := v.Text[:cut], v.Text[cut:]
	switch kind {
	case "shortlist": // multiple choice only: drop every option that no cheap run chose
		if v.Kind != "choice" {
			return "", false
		}
		var keep []string
		for _, line := range strings.Split(body, "\n") {
			if len(line) > 2 && line[0] >= 'A' && line[0] <= 'J' && line[1] == '.' && !slices.Contains(candidates, line[:1]) {
				continue
			}
			keep = append(keep, line)
		}
		return strings.Join(keep, "\n") + suffix, true
	case "hint":
		return body + "\n\nSeveral quick attempts at this problem ended with different answers: " + strings.Join(candidates, ", ") +
			". At most one of them is correct, and it is possible that none is. Decide carefully which answer is right." + suffix, true
	}
	log.Fatalf("unknown adjudication %q", kind)
	return "", false
}

func adjudicate(ctx context.Context, task string) {
	variants, runs := load(task)
	cheap := map[string][]votecache.Run{} // first greedy run + sampled runs with seeds 1-3
	for _, r := range runs {
		if r.Error == "" && (r.Mode == "nothink" && r.Seed <= 3 || r.Mode == "nothink0" && !slices.ContainsFunc(cheap[r.Variant], func(x votecache.Run) bool { return x.Mode == "nothink0" })) {
			cheap[r.Variant] = append(cheap[r.Variant], r)
		}
	}
	path := dir(task) + "adjudicate.jsonl"
	done := map[string]bool{}
	if old, err := dataset.JSONL[Verdict](path); err == nil {
		for _, t := range old {
			if t.Error == "" {
				done[fmt.Sprint(t.Variant, t.Name, t.Mode, t.Seed)] = true
			}
		}
	}
	a := open(path)
	for seed := range wanted() {
		type job struct {
			v      votecache.Variant
			text   string
			cands  []string
			goldIn bool
		}
		var todo []job
		for _, r := range runs { // keep the order of the recorded runs
			v := variants[r.Variant]
			if r.Mode != "nothink0" || done[fmt.Sprint(v.ID, *name, *mode, seed)] || slices.ContainsFunc(todo, func(j job) bool { return j.v.ID == v.ID }) {
				continue
			}
			var cands []string
			goldIn := false
			for _, c := range cheap[v.ID] {
				if c.Answer != "" && !slices.Contains(cands, c.Answer) {
					cands = append(cands, c.Answer)
				}
				goldIn = goldIn || c.Score == 1
			}
			slices.Sort(cands)
			if text, ok := tabled(v, *name, cands); ok && len(cands) > 1 {
				todo = append(todo, job{v, text, cands, goldIn})
			}
		}
		if *limit > 0 {
			todo = todo[:min(*limit, len(todo))]
		}
		score, tokens := 0.0, 0
		var mu sync.Mutex
		run.Map(todo, *workers, func(_ int, j job) struct{} {
			extra, budget := llm.Think(*mode == "think"), 4096
			if *mode == "think" {
				budget = 16384
			}
			res, err := llm.Chat(ctx, *url, llm.Request{Messages: llm.User(j.text), MaxTokens: budget, Seed: seed, Extra: extra})
			t := Verdict{Variant: j.v.ID, Name: *name, Mode: *mode, Seed: seed, Candidates: j.cands, GoldIn: j.goldIn, Response: res}
			if err != nil {
				t.Error = err.Error()
			} else {
				t.ReasoningTokens, _ = llm.Tokens(ctx, *url, res.Reasoning)
				t.Answer, t.Score = grade(j.v, res.Content)
			}
			a.write(t)
			mu.Lock()
			score, tokens = score+t.Score, tokens+t.CompletionTokens
			mu.Unlock()
			return struct{}{}
		})
		fmt.Printf("%s adjudicate=%s mode=%s seed=%d: %d variants, accuracy %.3f, mean tokens %.0f\n", task, *name, *mode, seed, len(todo), score/float64(max(len(todo), 1)), float64(tokens)/float64(max(len(todo), 1)))
	}
}

// Windowed is a thinking run on a server that forgets old thinking (context shift).
type Windowed struct {
	Variant string  `json:"variant"`
	Name    string  `json:"name"` // server setting
	Seed    int     `json:"seed"`
	Answer  string  `json:"answer"`
	Score   float64 `json:"score"`
	Error   string  `json:"error,omitempty"`
	llm.Response
}

func window(ctx context.Context, task string) {
	variants, runs := load(task)
	path := dir(task) + "window.jsonl"
	done := map[string]bool{}
	if old, err := dataset.JSONL[Windowed](path); err == nil {
		for _, t := range old {
			if t.Error == "" {
				done[fmt.Sprint(t.Variant, t.Name, t.Seed)] = true
			}
		}
	}
	a := open(path)
	for seed := range wanted() {
		var todo []votecache.Variant
		for _, r := range runs { // keep the order of the recorded runs
			v := variants[r.Variant]
			if r.Mode == "think" && r.Seed == 1 && (*phrasing < 0 || v.Phrasing == *phrasing) && !done[fmt.Sprint(v.ID, *name, seed)] {
				todo = append(todo, v)
			}
		}
		if *limit > 0 {
			todo = todo[:min(*limit, len(todo))]
		}
		score, tokens := 0.0, 0
		var mu sync.Mutex
		start := time.Now()
		run.Map(todo, *workers, func(_ int, v votecache.Variant) struct{} {
			extra := llm.Think(true)
			extra["n_keep"] = -1 // never drop the question
			res, err := llm.Chat(ctx, *url, llm.Request{Messages: llm.User(v.Text), MaxTokens: *maxTok, Seed: seed, Extra: extra})
			t := Windowed{Variant: v.ID, Name: *name, Seed: seed, Response: res}
			if err != nil {
				t.Error = err.Error()
			} else {
				t.ReasoningTokens, _ = llm.Tokens(ctx, *url, res.Reasoning)
				t.Answer, t.Score = grade(v, res.Content)
			}
			a.write(t)
			mu.Lock()
			score, tokens = score+t.Score, tokens+t.CompletionTokens
			mu.Unlock()
			return struct{}{}
		})
		wall := time.Since(start).Seconds()
		fmt.Printf("%s window=%s seed=%d: %d runs, accuracy %.3f, mean tokens %.0f, wall %.0f s, throughput %.1f tok/s\n", task, *name, seed, len(todo),
			score/float64(max(len(todo), 1)), float64(tokens)/float64(max(len(todo), 1)), wall, float64(tokens)/wall)
	}
}

func deep(ctx context.Context, task string) {
	variants, runs := load(task)
	var todo []votecache.Run
	for _, r := range runs {
		if r.Mode == "think" && r.FinishReason == "length" && r.Error == "" && len(todo) < *workers {
			todo = append(todo, r)
		}
	}
	start := time.Now()
	rows := run.Map(todo, *workers, func(i int, r votecache.Run) Completion {
		head, err := opening(ctx, variants[r.Variant].Text)
		if err != nil {
			log.Fatal(err)
		}
		res, err := complete(ctx, head+r.Reasoning, 384, i, true, 0)
		if err != nil {
			log.Fatal(err)
		}
		return res
	})
	wall, tokens, speed, prompt := time.Since(start).Seconds(), 0, 0.0, 0.0
	for _, r := range rows {
		tokens, speed, prompt = tokens+r.Predicted, speed+r.Timings.PerSecond, prompt+r.Timings.PromptMS/1000
	}
	n := float64(len(rows))
	out := map[string]any{"kind": "deep", "name": *name, "task": task, "workers": *workers, "requests": len(rows), "tokens": tokens, "wall_s": wall,
		"stream_tokens_per_s": speed / n, "sum_stream_tokens_per_s": speed, "prompt_s": prompt / n}
	open("output/explore/scale.jsonl").write(out)
	fmt.Println(out)
}

func scale(ctx context.Context, task string) {
	variants, runs := load(task)
	var texts []string
	for _, r := range runs {
		if r.Mode == "think" && r.Seed == 1 && r.ReasoningTokens > 1500 && len(texts) < 3**workers { // long enough to fill the token limit
			texts = append(texts, variants[r.Variant].Text)
		}
	}
	start := time.Now()
	rows := run.Map(texts, *workers, func(i int, text string) llm.Response {
		res, err := llm.Chat(ctx, *url, llm.Request{Messages: llm.User(text), MaxTokens: 768, Seed: i, Extra: llm.Think(true)})
		if err != nil {
			log.Fatal(err)
		}
		return res
	})
	wall, tokens, speed := time.Since(start).Seconds(), 0, 0.0
	for _, r := range rows {
		tokens, speed = tokens+r.CompletionTokens, speed+r.TokensPerSecond
	}
	out := map[string]any{"task": task, "workers": *workers, "requests": len(rows), "tokens": tokens, "wall_s": wall,
		"throughput_tokens_per_s": float64(tokens) / wall, "stream_tokens_per_s": speed / float64(len(rows))}
	open("output/explore/scale.jsonl").write(out)
	fmt.Println(out)
}

func main() {
	flag.Parse()
	ctx := context.Background()
	for _, task := range strings.Split(*tasks, ",") {
		switch *step {
		case "probe":
			probe(ctx, task)
		case "continue":
			resume(ctx, task)
		case "prefill":
			prefill(ctx, task)
		case "adjudicate":
			adjudicate(ctx, task)
		case "window":
			window(ctx, task)
		case "deep":
			deep(ctx, task)
		case "scale":
			scale(ctx, task)
		default:
			log.Fatalf("unknown step %q", *step)
		}
	}
}
