// Benchmark: answer from the openings of all articles, stop when the answer stands in them,
// otherwise read more (search loop, round 141).
//
//	receipt    the method
//	always     without the receipt: every question reads the second portion
//	flat       without the links: equal openings for all articles
//	noform     without the sub-questions
//
//	./bin/receipt -tasks longbench-hotpotqa,longbench-2wikimqa,longbench-musique -workers 12
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"strings"
	"time"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/bench"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/receipt"
)

func main() {
	arms := flag.String("arms", "receipt,always,flat,noform", "comma-separated arms")
	c := bench.Flags("receipt", "longbench-hotpotqa,longbench-2wikimqa,longbench-musique", false)
	always, flat, noform := receipt.Default, receipt.Default, receipt.Default
	always.Stop, flat.LinkedWeight, noform.Form = false, 1, false
	configs := map[string]receipt.Config{"receipt": receipt.Default, "always": always, "flat": flat, "noform": noform}

	slots := make(chan int, c.Workers) // one server slot per worker
	for i := range c.Workers {
		slots <- i
	}
	for _, arm := range strings.Split(*arms, ",") {
		config, ok := configs[arm]
		if !ok {
			log.Fatalf("unknown arm %q", arm)
		}
		c.Tag = arm
		c.Ask = func(ctx context.Context, c bench.Config, e dataset.Example) bench.Row {
			slot := <-slots
			defer func() { slots <- slot }()
			_, q, _ := strings.Cut(e.Prompt, "Question: ")
			start := time.Now()
			res, err := receipt.Answer(ctx, c.URL, slot, strings.TrimSuffix(q, "\nAnswer:"), e.Context, config)
			row := bench.Row{Example: e, Tag: c.Tag, Response: res.Response, Score: dataset.Grade(e, receipt.Final(res.Content)),
				OverheadSeconds: time.Since(start).Seconds() - res.Latency, OverheadTokens: res.ReadTokens - (res.PromptTokens - res.CachedTokens) + res.WrittenTokens - res.CompletionTokens,
				Note: fmt.Sprintf("stopped=%v calls=%d read_tokens=%d written_tokens=%d", res.Stopped, res.Calls, res.ReadTokens, res.WrittenTokens)}
			if err != nil {
				row.Error, row.Score = err.Error(), 0
			}
			return row
		}
		bench.Run(c)
	}
}
