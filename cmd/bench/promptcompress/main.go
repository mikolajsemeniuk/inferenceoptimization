// Benchmark: prompt compression on long-context QA. The context is cut to a share of its
// original size before the reference model sees it.
//
//	full                       no compression
//	first|random|bm25|embedding-R   keep the best ~100-word chunks up to ratio R
//	llm-R                      a small model extracts the relevant sentences
//	embedding-bN               keep the best chunks up to about N tokens, whatever the document length
//	                           (only with -only, e.g. -only embedding-b3000)
//	self-wN | selft-wN         read once: the reference model itself writes notes of at most N words from the
//	                           full document (self = without thinking, selft = with thinking), then answers
//	                           from the notes alone (only with -only)
//
//	make bench-promptcompress
package main

import (
	"context"
	"flag"
	"fmt"
	"hash/fnv"
	"slices"
	"strings"
	"time"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/bench"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/llm"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/promptcompress"
)

func main() {
	small := flag.String("small-url", "http://localhost:8102", "small model for llm compression")
	embed := flag.String("embed-url", "http://localhost:8103", "embedding server")
	only := flag.String("only", "", "comma-separated tags to run, e.g. full,embedding-0.25 (empty = all)")
	name := flag.String("name", "promptcompress", "output folder under output/")
	part := flag.String("part", "", "held = only the questions after the first 100 of each task (use with -n 0)")
	cap := flag.Int("think-budget", 0, "cap of thinking tokens, the answer is forced after it (0 = no cap)")
	c := bench.Flags("promptcompress", "longbench-hotpotqa,longbench-2wikimqa,longbench-musique", false)
	c.Name = *name
	if *cap > 0 {
		c.Extra = llm.Budget(*cap)
	}
	if *part == "held" {
		held := map[string]bool{}
		for _, task := range c.Tasks {
			all, _ := dataset.Load(task)
			for _, e := range dataset.Sample(all, 0, c.Seed)[100:] {
				held[e.ID] = true
			}
		}
		c.Keep = func(e dataset.Example) bool { return held[e.ID] }
	}

	// the question is the last "Question: ..." line of the prompt
	question := func(e dataset.Example) string {
		_, q, _ := strings.Cut(e.Prompt, "Question: ")
		return strings.TrimSuffix(q, "\nAnswer:")
	}
	type method func(ctx context.Context, e dataset.Example, ratio float64) (string, int)
	chunked := func(score func(ctx context.Context, q string, chunks []string, e dataset.Example) []float64) method {
		return func(ctx context.Context, e dataset.Example, ratio float64) (string, int) {
			chunks := promptcompress.Chunks(e.Context, 100)
			return promptcompress.Keep(chunks, score(ctx, question(e), chunks, e), ratio), 0
		}
	}
	methods := map[string]method{
		"first": chunked(func(_ context.Context, _ string, ch []string, _ dataset.Example) []float64 {
			return promptcompress.ScoreFirst(ch)
		}),
		"random": chunked(func(_ context.Context, _ string, ch []string, e dataset.Example) []float64 {
			h := fnv.New64a()
			h.Write([]byte(e.ID))
			return promptcompress.ScoreRandom(ch, h.Sum64())
		}),
		"bm25": chunked(func(_ context.Context, q string, ch []string, _ dataset.Example) []float64 {
			return promptcompress.ScoreBM25(q, ch)
		}),
		"embedding": chunked(func(ctx context.Context, q string, ch []string, _ dataset.Example) []float64 {
			s, _ := promptcompress.ScoreEmbedding(ctx, *embed, q, ch)
			return s
		}),
		"llm": func(ctx context.Context, e dataset.Example, ratio float64) (string, int) {
			words := int(ratio * float64(len(strings.Fields(e.Context))))
			out, res, _ := promptcompress.LLM(ctx, *small, question(e), e.Context, words)
			return out, res.PromptTokens + res.CompletionTokens
		},
	}

	type variant struct {
		name  string
		ratio float64
	}
	variants := []variant{{"full", 1}}
	for _, r := range []float64{0.5, 0.25, 0.1, 0.05} {
		for _, m := range []string{"first", "random", "bm25", "embedding"} {
			variants = append(variants, variant{m, r})
		}
	}
	variants = append(variants, variant{"llm", 0.1}, variant{"llm", 0.03})
	// token budgets: a ratio above 1 is read as a budget in tokens (LongBench English: ~4.4 characters per token)
	const charsPerToken = 4.4
	for _, tag := range strings.Split(*only, ",") {
		var tokens int
		if n, _ := fmt.Sscanf(tag, "embedding-b%d", &tokens); n == 1 {
			variants = append(variants, variant{"embedding", float64(tokens)})
		}
		var words int
		if n, _ := fmt.Sscanf(tag, "self-w%d", &words); n == 1 {
			variants = append(variants, variant{"self", float64(words)})
		}
		if n, _ := fmt.Sscanf(tag, "selft-w%d", &words); n == 1 {
			variants = append(variants, variant{"selft", float64(words)})
		}
	}

	for _, v := range variants {
		c.Tag = v.name
		if v.name != "full" {
			c.Tag = fmt.Sprintf("%s-%.2f", v.name, v.ratio)
		}
		if v.ratio > 1 {
			c.Tag = fmt.Sprintf("%s-b%.0f", v.name, v.ratio)
		}
		notes := v.name == "self" || v.name == "selft"
		if notes {
			c.Tag = fmt.Sprintf("%s-w%.0f", v.name, v.ratio)
		}
		if *only != "" && !slices.Contains(strings.Split(*only, ","), c.Tag) {
			continue
		}
		c.Ask = func(ctx context.Context, c bench.Config, e dataset.Example) bench.Row {
			original := len(e.Context)
			start, tokens := time.Now(), 0
			extra := ""
			if notes { // read once: notes from the full document by the reference model, then the document is dropped
				words, limit := int(v.ratio), 2*int(v.ratio)
				if v.name == "selft" {
					limit += 2048
				}
				prompt := fmt.Sprintf("%s\n\nDo not answer the question below. Copy from the text above the facts needed to answer it, including the facts that link one passage to another, as short notes of at most %d words.\n\nQuestion: %s", e.Context, words, question(e))
				res, _ := llm.Chat(ctx, c.URL, llm.Request{Messages: llm.User(prompt), MaxTokens: limit, Extra: llm.Think(v.name == "selft")})
				thought, _ := llm.Tokens(ctx, c.URL, res.Reasoning)
				extra = fmt.Sprintf(" notes_prompt_tokens=%d notes_tokens=%d notes_thinking_tokens=%d notes_s=%.2f", res.PromptTokens, res.CompletionTokens, thought, res.Latency)
				tokens = res.PromptTokens + res.CompletionTokens
				if res.Content != "" {
					e.Context = res.Content
				}
			} else if v.ratio > 1 { // token budget
				chunks := promptcompress.Chunks(e.Context, 100)
				scores, _ := promptcompress.ScoreEmbedding(ctx, *embed, question(e), chunks)
				e.Context = promptcompress.KeepChars(chunks, scores, int(v.ratio*charsPerToken))
			} else if v.name != "full" {
				e.Context, tokens = methods[v.name](ctx, e, v.ratio)
			}
			overhead := time.Since(start).Seconds()
			row := bench.Ask(ctx, c, e)
			row.OverheadSeconds, row.OverheadTokens = overhead, tokens
			row.Note = fmt.Sprintf("chars=%d original_chars=%d", len(e.Context), original) + extra
			return row
		}
		bench.Run(c)
	}
}
