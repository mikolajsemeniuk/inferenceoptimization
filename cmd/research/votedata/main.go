// Research data for the vote cache (see research.md): a repetitive stream for a reasoning model
// with several phrasings per problem, near-miss problems and several sampled answers per request.
//
//	gsmsym   GSM-Symbolic: per template two instances (same story, other numbers = near-miss with
//	         its own gold answer), each instance in three phrasings (original + 2 paraphrases)
//	mmlupro  MMLU-Pro: per question four phrasings (original + 3 paraphrases of the stem)
//
// Steps (each is resumable, rows are appended as they arrive):
//
//	-step variants   build output/votedata/<task>/variants.jsonl
//	-step embed      embeddings.jsonl (bge-m3)
//	-step run        runs.jsonl: every variant answered in -mode think|nothink0|nothink for -seeds
//	-step gate       gate.jsonl: "same problem, only reworded?" for every variant against its nearest variants
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"regexp"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/llm"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/run"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/vector"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/votecache"
)

var (
	url     = flag.String("url", "http://localhost:8101", "llama-server base URL")
	embed   = flag.String("embed-url", "http://localhost:8103", "embedding server")
	step    = flag.String("step", "", "variants | embed | run | gate")
	tasks   = flag.String("tasks", "gsmsym,mmlupro", "comma-separated tasks")
	n       = flag.Int("n", 100, "problems per task (templates for gsmsym, questions for mmlupro)")
	mode    = flag.String("mode", "think", "think | nothink0 (greedy, with logprobs) | nothink (temperature 0.7)")
	seeds   = flag.String("seeds", "1", "comma-separated sampling seeds")
	workers = flag.Int("workers", 40, "concurrent requests")
	maxTok  = flag.Int("max-tokens", 8192, "generation limit for thinking runs")
	topK    = flag.Int("k", 6, "neighbours per variant checked by the gate")
)

func dir(task string) string { return "output/votedata/" + task + "/" }

// appender writes JSONL rows as they arrive, so an interrupted run keeps its work.
type appender struct {
	mu sync.Mutex
	f  *os.File
}

func open(path string) *appender {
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

var digits = regexp.MustCompile(`\d[\d,]*(\.\d+)?`)

// numbers is the sorted list of numbers in a text, used to check that a paraphrase kept them.
func numbers(s string) string {
	all := digits.FindAllString(s, -1)
	for i, x := range all {
		all[i] = strings.TrimRight(strings.ReplaceAll(x, ",", ""), ".")
	}
	sort.Strings(all)
	return strings.Join(all, " ")
}

var styles = []string{"", " Change the order of the sentences where that is possible.", " Use a more formal tone.", " Use simple, everyday words."}

// paraphrase rewrites body; for number tasks it retries until the numbers are unchanged.
func paraphrase(ctx context.Context, body string, k int, checkNumbers bool) (string, bool) {
	prompt := "Rewrite the problem below using different wording and sentence structure. Keep every number, name, quantity and the final question exactly equivalent, so the answer does not change." +
		styles[k%len(styles)] + " Output only the rewritten problem.\n\n" + body
	extra := llm.Think(false)
	extra["temperature"] = 0.7
	out := ""
	for try := range 5 {
		res, err := llm.Chat(ctx, *url, llm.Request{Messages: llm.User(prompt), MaxTokens: 1024, Seed: 100*k + try, Extra: extra})
		if err != nil {
			log.Fatal(err)
		}
		out = res.Content
		if out != "" && out != body && (!checkNumbers || numbers(out) == numbers(body)) {
			return out, true
		}
	}
	return out, false
}

type symbolic struct {
	ID       int    `json:"id"`
	Instance int    `json:"instance"`
	Question string `json:"question"`
	Answer   string `json:"answer"`
}

const gsmSuffix = "\n\nSolve the problem. Finish with a line of the form \"Answer: <number>\"."

// bases returns the unparaphrased requests of a task: (problem, class, body, suffix, kind, gold).
func bases(task string) []votecache.Variant {
	var out []votecache.Variant
	switch task {
	case "gsmsym":
		rows, err := dataset.JSONL[symbolic](dataset.Root + "apple/GSM-Symbolic/main/test.jsonl")
		if err != nil {
			log.Fatal(err)
		}
		byTemplate := map[int][]symbolic{}
		for _, r := range rows {
			byTemplate[r.ID] = append(byTemplate[r.ID], r)
		}
		ids := slices.Sorted(func(yield func(int) bool) {
			for id := range byTemplate {
				if !yield(id) {
					return
				}
			}
		})
		gold := func(r symbolic) string {
			_, g, _ := strings.Cut(r.Answer, "####")
			return strings.TrimSpace(g)
		}
		for _, id := range ids[:min(*n, len(ids))] {
			inst := byTemplate[id]
			sort.Slice(inst, func(i, j int) bool { return inst[i].Instance < inst[j].Instance })
			pick := []symbolic{inst[0]}
			for _, r := range inst[1:] { // the near-miss must have another answer
				if gold(r) != gold(inst[0]) {
					pick = append(pick, r)
					break
				}
			}
			for _, r := range pick {
				out = append(out, votecache.Variant{Task: task, Kind: "number", Problem: fmt.Sprint("gsmsym-", id),
					Class: fmt.Sprintf("gsmsym-%d-%d", id, r.Instance), Text: r.Question + gsmSuffix, Answers: []string{gold(r)}})
			}
		}
	case "mmlupro":
		all, err := dataset.Load("mmlupro")
		if err != nil {
			log.Fatal(err)
		}
		for _, e := range dataset.Sample(all, 200, 1)[:*n] { // the questions of output/baseline
			out = append(out, votecache.Variant{Task: task, Kind: "choice", Problem: e.ID, Class: e.ID, Text: e.Prompt, Answers: e.Answers})
		}
	default:
		log.Fatalf("unknown task %q", task)
	}
	return out
}

func variants(ctx context.Context, task string) {
	path := dir(task) + "variants.jsonl"
	if _, err := os.Stat(path); err == nil {
		fmt.Println(path, "exists, skipped")
		return
	}
	base := bases(task)
	extra := map[string]int{"gsmsym": 2, "mmlupro": 3}[task]
	type job struct {
		b votecache.Variant
		k int
	}
	var jobs []job
	for _, b := range base {
		for k := range extra + 1 {
			jobs = append(jobs, job{b, k})
		}
	}
	bad := 0
	var mu sync.Mutex
	out := run.Map(jobs, *workers, func(_ int, j job) votecache.Variant {
		v := j.b
		v.ID, v.Phrasing, v.Checked = fmt.Sprintf("%s-p%d", v.Class, j.k), j.k, true
		if j.k == 0 {
			return v
		}
		body, suffix, sep := "", "", "\n\n"
		if task == "mmlupro" { // keep the options, rewrite only the stem
			body, suffix, _ = strings.Cut(v.Text, "\nA. ")
			suffix, sep = "A. "+suffix, "\n"
		} else {
			body, suffix, _ = strings.Cut(v.Text, "\n\n")
		}
		p, ok := paraphrase(ctx, body, j.k, task == "gsmsym")
		if !ok {
			mu.Lock()
			bad++
			mu.Unlock()
		}
		v.Text, v.Checked = p+sep+suffix, ok
		return v
	})
	os.MkdirAll(dir(task), 0o755)
	a := open(path)
	for _, v := range out {
		a.write(v)
	}
	fmt.Printf("%s: %d variants of %d classes, %d paraphrases failed the number check\n", task, len(out), len(base), bad)
}

func load(task string) []votecache.Variant {
	v, err := dataset.JSONL[votecache.Variant](dir(task) + "variants.jsonl")
	if err != nil {
		log.Fatal(err)
	}
	return v
}

func embeddings(ctx context.Context, task string) {
	vs := load(task)
	os.Remove(dir(task) + "embeddings.jsonl")
	a := open(dir(task) + "embeddings.jsonl")
	for start := 0; start < len(vs); start += 16 {
		var texts []string
		for _, v := range vs[start:min(start+16, len(vs))] {
			texts = append(texts, v.Text)
		}
		vecs, err := llm.Embed(ctx, *embed, texts)
		if err != nil {
			log.Fatal(err)
		}
		for i, x := range vecs {
			a.write(votecache.Embedding{ID: vs[start+i].ID, Vec: vector.Normalize(x)})
		}
	}
	fmt.Println(task, "embedded", len(vs))
}

func runs(ctx context.Context, task string) {
	vs := load(task)
	path := dir(task) + "runs.jsonl"
	done := map[string]bool{}
	if old, err := dataset.JSONL[votecache.Run](path); err == nil {
		for _, r := range old {
			if r.Error == "" {
				done[fmt.Sprint(r.Variant, r.Mode, r.Seed)] = true
			}
		}
	}
	a := open(path)
	for _, s := range strings.Split(*seeds, ",") {
		seed, err := strconv.Atoi(s)
		if err != nil {
			log.Fatal(err)
		}
		var todo []votecache.Variant
		for _, v := range vs {
			if !done[fmt.Sprint(v.ID, *mode, seed)] {
				todo = append(todo, v)
			}
		}
		score, tokens := 0.0, 0
		var mu sync.Mutex
		run.Map(todo, *workers, func(_ int, v votecache.Variant) struct{} {
			var extra map[string]any
			limit := 4096
			switch *mode {
			case "think":
				extra, limit = llm.Think(true), *maxTok
			case "nothink0":
				extra = llm.Think(false)
				extra["logprobs"], extra["top_logprobs"] = true, 5
			case "nothink":
				extra = llm.Think(false)
				extra["temperature"] = 0.7
			default:
				log.Fatalf("unknown mode %q", *mode)
			}
			res, err := llm.Chat(ctx, *url, llm.Request{Messages: llm.User(v.Text), MaxTokens: limit, Seed: seed, Extra: extra})
			r := votecache.Run{Variant: v.ID, Mode: *mode, Seed: seed, Response: res}
			if err != nil {
				r.Error = err.Error()
			} else {
				e := dataset.Example{Kind: v.Kind, Answers: v.Answers}
				r.ReasoningTokens, _ = llm.Tokens(ctx, *url, res.Reasoning)
				r.Answer, r.Score = dataset.Extract(e, res.Content), dataset.Grade(e, res.Content)
			}
			a.write(r)
			mu.Lock()
			score, tokens = score+r.Score, tokens+r.CompletionTokens
			mu.Unlock()
			return struct{}{}
		})
		fmt.Printf("%s mode=%s seed=%d: %d runs, accuracy %.3f, mean tokens %.0f\n", task, *mode, seed, len(todo), score/float64(max(len(todo), 1)), float64(tokens)/float64(max(len(todo), 1)))
	}
}

func gate(ctx context.Context, task string) {
	vs := load(task)
	embs, err := dataset.JSONL[votecache.Embedding](dir(task) + "embeddings.jsonl")
	if err != nil {
		log.Fatal(err)
	}
	vec := map[string][]float32{}
	for _, e := range embs {
		vec[e.ID] = e.Vec
	}
	path := dir(task) + "gate.jsonl"
	done := map[string]bool{}
	if old, err := dataset.JSONL[votecache.Gate](path); err == nil {
		for _, g := range old {
			done[g.Query+"|"+g.Candidate] = true
		}
	}
	type pair struct {
		q, c votecache.Variant
		sim  float32
	}
	var pairs []pair
	for _, q := range vs {
		type cand struct {
			v   votecache.Variant
			sim float32
		}
		var cs []cand
		for _, c := range vs {
			if c.ID != q.ID {
				cs = append(cs, cand{c, vector.Dot(vec[q.ID], vec[c.ID])})
			}
		}
		sort.Slice(cs, func(i, j int) bool { return cs[i].sim > cs[j].sim })
		for _, c := range cs[:min(*topK, len(cs))] {
			if !done[q.ID+"|"+c.v.ID] {
				pairs = append(pairs, pair{q, c.v, c.sim})
			}
		}
	}
	a := open(path)
	yes := 0
	var mu sync.Mutex
	run.Map(pairs, *workers, func(_ int, p pair) struct{} {
		same, res, err := votecache.SameProblem(ctx, *url, p.q.Text, p.c.Text)
		if err != nil {
			log.Fatal(err)
		}
		a.write(votecache.Gate{Query: p.q.ID, Candidate: p.c.ID, Similarity: p.sim, Same: same, Truth: p.q.Class == p.c.Class,
			Raw: res.Content, Latency: res.Latency, PromptTokens: res.PromptTokens, CompletionTokens: res.CompletionTokens})
		if same {
			mu.Lock()
			yes++
			mu.Unlock()
		}
		return struct{}{}
	})
	fmt.Printf("%s gate: %d pairs checked, %d accepted\n", task, len(pairs), yes)
}

func main() {
	flag.Parse()
	ctx := context.Background()
	for _, task := range strings.Split(*tasks, ",") {
		switch *step {
		case "variants":
			variants(ctx, task)
		case "embed":
			embeddings(ctx, task)
		case "run":
			runs(ctx, task)
		case "gate":
			gate(ctx, task)
		default:
			log.Fatalf("unknown step %q", *step)
		}
	}
}
