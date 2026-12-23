// Research tool for the "sufficiency ladder": is there a cheap signal, available before the model starts
// thinking, that says whether a compressed document still holds what the question needs?
//
// For every question and every compression ratio (same chunks as cmd/bench/promptcompress keeps) it stores
//
//   - the model's own one-word verdict "do the passages contain all the information?" with P(yes),
//
//   - the no-thinking answer with its token probabilities,
//
//   - the retrieval scores of the chunks.
//
//     go run ./cmd/research/ladder -part seen     # the 100 questions per task of the accuracy grid
//     go run ./cmd/research/ladder -part held     # the other 100 per task
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"maps"
	"math"
	"sort"
	"strings"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/llm"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/output"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/promptcompress"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/run"
)

// Row is one question at one compression ratio.
type Row struct {
	ID           string    `json:"id"`
	Task         string    `json:"task"`
	Ratio        float64   `json:"ratio"`
	Chars        int       `json:"chars"`
	PromptTokens int       `json:"prompt_tokens"`
	PYes         float64   `json:"p_yes"` // probability of verdict A (passages are sufficient) in the first token
	PNo          float64   `json:"p_no"`  // probability of verdict B (something is missing)
	Verdict      string    `json:"verdict"`
	Answer       string    `json:"answer"` // no-thinking answer
	Score        float64   `json:"score"`  // its grade
	LogprobMean  float64   `json:"logprob_mean"`
	LogprobMin   float64   `json:"logprob_min"`
	LogprobFirst float64   `json:"logprob_first"`
	Chunks       int       `json:"chunks"`
	Top          []float64 `json:"top"`       // the 20 best retrieval scores of the document
	Threshold    float64   `json:"threshold"` // lowest retrieval score among the kept chunks
	Error        string    `json:"error,omitempty"`
}

// Letters, not yes/no: with yes/no the model answers the question itself when the question is a yes/no question.
const verdict = "Question: %s\n\nDo not answer the question. Judge the passages above: do they contain all the information needed to answer it?\nA. Yes, everything needed is there.\nB. No, something needed is missing.\nReply with one letter: A or B."

func question(e dataset.Example) string {
	_, q, _ := strings.Cut(e.Prompt, "Question: ")
	return strings.TrimSuffix(q, "\nAnswer:")
}

func main() {
	url := flag.String("url", "http://localhost:8101", "llama-server base URL")
	embed := flag.String("embed-url", "http://localhost:8103", "embedding server")
	part := flag.String("part", "seen", "seen = first 100 questions per task (seed 1), held = the rest")
	workers := flag.Int("workers", 12, "concurrent questions")
	limit := flag.Int("limit", 0, "questions per task (0 = all of the part)")
	tasks := flag.String("tasks", "longbench-hotpotqa,longbench-2wikimqa,longbench-musique", "comma-separated tasks")
	flag.Parse()
	ctx := context.Background()
	ratios := []float64{0.05, 0.10, 0.25, 0.50, 1}

	for _, task := range strings.Split(*tasks, ",") {
		all, err := dataset.Load(task)
		if err != nil {
			log.Fatal(err)
		}
		all = dataset.Sample(all, 0, 1) // same order as the benchmark: its first 100 are the grid questions
		examples := all[:100]
		if *part == "held" {
			examples = all[100:]
		}
		if *limit > 0 {
			examples = examples[:min(*limit, len(examples))]
		}
		rows := run.Map(examples, *workers, func(_ int, e dataset.Example) []Row {
			chunks := promptcompress.Chunks(e.Context, 100)
			scores, err := promptcompress.ScoreEmbedding(ctx, *embed, question(e), chunks)
			top := append([]float64(nil), scores...)
			sort.Sort(sort.Reverse(sort.Float64Slice(top)))
			var out []Row
			for _, ratio := range ratios {
				r := Row{ID: e.ID, Task: e.Task, Ratio: ratio, Chunks: len(chunks), Top: top[:min(20, len(top))]}
				if err != nil {
					r.Error = err.Error()
					out = append(out, r)
					continue
				}
				text := e.Context
				if ratio < 1 {
					text = promptcompress.Keep(chunks, scores, ratio)
				}
				r.Chars, r.Threshold = len(text), math.Inf(1)
				for i, c := range chunks {
					if len(c) > 20 && (ratio == 1 || strings.Contains(text, c)) {
						r.Threshold = min(r.Threshold, scores[i])
					}
				}
				if math.IsInf(r.Threshold, 1) { // no chunk matched (very short chunks): JSON has no infinity
					r.Threshold = 0
				}
				extra := llm.Think(false)
				maps.Copy(extra, map[string]any{"logprobs": true, "top_logprobs": 10})
				// 1. the verdict: one token, we only need its probabilities
				v, err1 := llm.Chat(ctx, *url, llm.Request{Messages: llm.User(text + "\n\n" + fmt.Sprintf(verdict, question(e))), MaxTokens: 2, Extra: extra})
				r.Verdict = v.Content
				if len(v.Logprobs) > 0 {
					for _, t := range v.Logprobs[0].Top {
						switch strings.ToLower(strings.TrimSpace(t.Token)) {
						case "a":
							r.PYes += math.Exp(t.Logprob)
						case "b":
							r.PNo += math.Exp(t.Logprob)
						}
					}
				}
				// 2. the no-thinking answer on the same document (the document prefix is already in the KV cache)
				e2 := e
				e2.Context = text
				a, err2 := llm.Chat(ctx, *url, llm.Request{Messages: llm.User(e2.Text()), MaxTokens: 64, Extra: extra})
				r.Answer, r.Score, r.PromptTokens = a.Content, dataset.Grade(e, a.Content), a.PromptTokens
				if n := len(a.Logprobs); n > 0 {
					r.LogprobFirst, r.LogprobMin = a.Logprobs[0].Logprob, a.Logprobs[0].Logprob
					for _, t := range a.Logprobs {
						r.LogprobMean += t.Logprob / float64(n)
						r.LogprobMin = min(r.LogprobMin, t.Logprob)
					}
				}
				for _, err := range []error{err1, err2} {
					if err != nil {
						r.Error = err.Error()
					}
				}
				out = append(out, r)
			}
			return out
		})
		var flat []Row
		errors := 0
		for _, rs := range rows {
			for _, r := range rs {
				if r.Error != "" {
					errors++
				}
				flat = append(flat, r)
			}
		}
		if err := output.JSONL(fmt.Sprintf("output/explore/ladder/probe-%s/%s.jsonl", *part, task), flat); err != nil {
			log.Fatal(err)
		}
		for _, ratio := range ratios {
			n, yes, f1 := 0, 0.0, 0.0
			for _, r := range flat {
				if r.Ratio == ratio {
					n, yes, f1 = n+1, yes+r.PYes, f1+r.Score
				}
			}
			fmt.Printf("%-20s ratio=%.2f n=%d mean P(yes)=%.3f nothink F1=%.3f errors=%d\n", task, ratio, n, yes/float64(n), f1/float64(n), errors)
		}
	}
}
