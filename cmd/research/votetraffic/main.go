// Research question Q8 (research.md): how many votes does real traffic give per cache entry?
// Counts the sizes of the equivalence classes in the vCache request streams (no model needed).
//
//	go run ./cmd/research/votetraffic
package main

import (
	"fmt"
	"log"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/output"
)

type traffic struct {
	Dataset  string  `json:"dataset"`
	Requests int     `json:"requests"`
	Classes  int     `json:"classes"`
	In2      float64 `json:"requests_in_classes_of_2_or_more"`
	In3      float64 `json:"requests_in_classes_of_3_or_more"`
	In5      float64 `json:"requests_in_classes_of_5_or_more"`
	In10     float64 `json:"requests_in_classes_of_10_or_more"`
	// a cache that needs k answers before it trusts an entry can serve at most this share of requests
	Servable1 float64 `json:"servable_after_1_vote"`
	Servable2 float64 `json:"servable_after_2_votes"`
	Servable3 float64 `json:"servable_after_3_votes"`
}

func count(name string, classes []int64) traffic {
	size := map[int64]int{}
	for _, c := range classes {
		size[c]++
	}
	t := traffic{Dataset: name, Requests: len(classes), Classes: len(size)}
	n := float64(len(classes))
	for _, s := range size {
		for _, x := range []struct {
			min int
			at  *float64
		}{{2, &t.In2}, {3, &t.In3}, {5, &t.In5}, {10, &t.In10}} {
			if s >= x.min {
				*x.at += float64(s) / n
			}
		}
		t.Servable1 += float64(max(s-1, 0)) / n
		t.Servable2 += float64(max(s-2, 0)) / n
		t.Servable3 += float64(max(s-3, 0)) / n
	}
	return t
}

func main() {
	var out []traffic
	arena, err := dataset.Parquet[struct {
		Class int64 `parquet:"ID_Set"`
	}](dataset.Root + "vCache/SemBenchmarkLmArena/train.parquet")
	if err != nil {
		log.Fatal(err)
	}
	search, err := dataset.Parquet[struct {
		Class int64 `parquet:"id_set"`
	}](dataset.Root + "vCache/SemBenchmarkSearchQueries/train.parquet")
	if err != nil {
		log.Fatal(err)
	}
	for name, rows := range map[string]int{"lmarena": len(arena), "search": len(search)} {
		classes := make([]int64, rows)
		for i := range classes {
			if name == "lmarena" {
				classes[i] = arena[i].Class
			} else {
				classes[i] = search[i].Class
			}
		}
		t := count(name, classes)
		out = append(out, t)
		fmt.Printf("%+v\n", t)
	}
	if err := output.JSON("output/votetraffic/summary.json", out); err != nil {
		log.Fatal(err)
	}
}
