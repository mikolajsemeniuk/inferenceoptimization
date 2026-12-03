// Research side test (research.md, idea C): could the answer cached for another phrasing of a
// problem serve as a draft for speculative decoding? Measures, without any model, which share of
// the words of one recorded output an n-gram lookup in another recorded output would predict.
//
//	go run ./cmd/research/votedraft -tasks gsmsym,mmlupro
package main

import (
	"flag"
	"fmt"
	"log"
	"strings"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/output"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/votecache"
)

// predicted is the share of target words that follow from the previous n words by a lookup in source.
func predicted(source, target []string, n int) (hits, total int) {
	next := map[string]string{}
	for i := n; i < len(source); i++ {
		key := strings.Join(source[i-n:i], " ")
		if _, seen := next[key]; !seen {
			next[key] = source[i]
		}
	}
	for i := n; i < len(target); i++ {
		if next[strings.Join(target[i-n:i], " ")] == target[i] {
			hits++
		}
	}
	return hits, len(target)
}

type result struct {
	Task      string  `json:"task"`
	Pair      string  `json:"pair"` // where the draft comes from
	Part      string  `json:"part"` // reasoning | answer
	N         int     `json:"ngram"`
	Pairs     int     `json:"pairs"`
	Predicted float64 `json:"predicted_share"`
}

func main() {
	tasks := flag.String("tasks", "gsmsym,mmlupro", "comma-separated tasks")
	n := flag.Int("ngram", 3, "context words of the lookup")
	flag.Parse()
	var out []result
	for _, task := range strings.Split(*tasks, ",") {
		w, err := votecache.Load("output/votedata/" + task + "/")
		if err != nil {
			log.Fatal(err)
		}
		type acc struct{ hits, total, pairs int }
		sums := map[[2]string]*acc{}
		add := func(pair, part, source, target string) {
			k := [2]string{pair, part}
			if sums[k] == nil {
				sums[k] = &acc{}
			}
			h, t := predicted(strings.Fields(source), strings.Fields(target), *n)
			sums[k].hits, sums[k].total, sums[k].pairs = sums[k].hits+h, sums[k].total+t, sums[k].pairs+1
		}
		for i, a := range w.Variants {
			for j, b := range w.Variants {
				if i == j && len(w.Runs[i]["think"]) < 2 || a.Problem != b.Problem || len(w.Runs[i]["think"]) == 0 || len(w.Runs[j]["think"]) == 0 {
					continue
				}
				src, dst := w.Runs[i]["think"][0], w.Runs[j]["think"][0]
				pair := "other phrasing, same problem"
				switch {
				case i == j:
					pair, dst = "same text, other seed", w.Runs[i]["think"][1]
				case a.Class != b.Class:
					pair = "same template, other numbers"
				}
				add(pair, "reasoning", src.Reasoning, dst.Reasoning)
				add(pair, "answer", src.Content, dst.Content)
				add(pair, "answer drafted from cached reasoning+answer", src.Reasoning+" "+src.Content, dst.Content)
			}
		}
		for k, s := range sums {
			r := result{task, k[0], k[1], *n, s.pairs, float64(s.hits) / float64(max(s.total, 1))}
			out = append(out, r)
			fmt.Printf("%-8s %-30s %-44s pairs=%-5d predicted=%.3f\n", r.Task, r.Pair, r.Part, r.Pairs, r.Predicted)
		}
	}
	if err := output.JSON("output/votedraft/summary.json", out); err != nil {
		log.Fatal(err)
	}
}
