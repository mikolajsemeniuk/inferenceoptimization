// Builds new multi-hop question sets in the format of LongBench: full Wikipedia articles (snapshot 20231101.en)
// of the supporting and the distractor titles of HotpotQA, 2WikiMultihopQA and MuSiQue (dev splits), in random
// order, at most 12000 words (-fill: always about -words, topped up with the articles of similar questions). Questions that occur in LongBench or LongBench-E are left out.
//
//	go run ./cmd/tools/buildsets   ->  datasets/sweetspot/<set>.jsonl  (sealed, a1, a2, ...)
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"math/rand/v2"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/metrics"
	"github.com/parquet-go/parquet-go"
)

type question struct {
	ID, Task, Text string
	Answers        []string
	Gold, Other    []string // titles
}

type wikiRow struct {
	ID       string `parquet:"id"`
	Question string `parquet:"question"`
	Answer   string `parquet:"answer"`
	Facts    struct {
		Title []string `parquet:"title,list"`
	} `parquet:"supporting_facts"`
	Context struct {
		Title []string `parquet:"title,list"`
	} `parquet:"context"`
}

func split(titles, gold []string) (g, o []string) {
	in, seen := map[string]bool{}, map[string]bool{}
	for _, t := range gold {
		in[t] = true
	}
	for _, t := range titles {
		if seen[t] {
			continue
		}
		seen[t] = true
		if in[t] {
			g = append(g, t)
		} else {
			o = append(o, t)
		}
	}
	return g, o
}

func wiki(task, path string) []question {
	rows, err := dataset.Parquet[wikiRow](dataset.Root + path)
	check(err)
	out := make([]question, len(rows))
	for i, r := range rows {
		g, o := split(r.Context.Title, r.Facts.Title)
		out[i] = question{task + "-" + r.ID, task, r.Question, []string{r.Answer}, g, o}
	}
	return out
}

func musique() []question {
	rows, err := dataset.JSONL[struct {
		ID, Question, Answer string
		Aliases              []string `json:"answer_aliases"`
		Paragraphs           []struct {
			Title string `json:"title"`
			Gold  bool   `json:"is_supporting"`
		} `json:"paragraphs"`
	}](dataset.Root + "dgslibisey/musique/dev.jsonl")
	check(err)
	out := make([]question, len(rows))
	for i, r := range rows {
		var all, gold []string
		for _, p := range r.Paragraphs {
			all = append(all, p.Title)
			if p.Gold {
				gold = append(gold, p.Title)
			}
		}
		g, o := split(all, gold)
		out[i] = question{"musique-" + r.ID, "musique", r.Question, append([]string{r.Answer}, r.Aliases...), g, o}
	}
	return out
}

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func articles(need map[string]bool, workers int) map[string]string {
	files, _ := filepath.Glob(dataset.Root + "wikimedia/wikipedia/20231101.en/*.parquet")
	out, mu, wg, jobs := map[string]string{}, sync.Mutex{}, sync.WaitGroup{}, make(chan string)
	for range workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for path := range jobs {
				f, err := os.Open(path)
				check(err)
				type article struct {
					Title string `parquet:"title"`
					Text  string `parquet:"text"`
				}
				r := parquet.NewGenericReader[article](f)
				buf := make([]article, 256)
				for {
					n, err := r.Read(buf)
					for _, a := range buf[:n] {
						if need[a.Title] {
							mu.Lock()
							out[strings.Clone(a.Title)] = strings.Clone(a.Text)
							mu.Unlock()
						}
					}
					if err == io.EOF {
						break
					}
					check(err)
				}
				r.Close()
				f.Close()
			}
		}()
	}
	for _, f := range files {
		jobs <- f
	}
	close(jobs)
	wg.Wait()
	return out
}

func main() {
	sealed := flag.Int("sealed", 250, "sealed questions per task")
	size := flag.Int("size", 100, "questions per task in one acceptance set")
	pool := flag.Int("pool", 1300, "questions per task whose articles are looked up")
	skip := flag.Int("skip", 0, "leave out the first questions of the shuffled task, so that two calls share none")
	prefix := flag.String("prefix", "", "put before the ids")
	limit := flag.Int("words", 12000, "longest document in words")
	workers := flag.Int("workers", 4, "parquet files read at once")
	fill := flag.Bool("fill", false, "fill the document up to -words with articles of the most similar questions of the task")
	outDir := flag.String("out", dataset.Root+"sweetspot", "output folder")
	flag.Parse()

	used := map[string]bool{}
	for _, s := range []string{"hotpotqa", "2wikimqa", "musique", "hotpotqa_e", "2wikimqa_e"} {
		rows, err := dataset.JSONL[struct{ Input string }](dataset.Root + "zai-org/LongBench/data/" + s + ".jsonl")
		check(err)
		for _, r := range rows {
			used[metrics.Normalize(r.Input)] = true
		}
	}
	tasks := [][]question{
		wiki("hotpotqa", "hotpotqa/hotpot_qa/distractor/validation-00000-of-00001.parquet"),
		wiki("2wikimqa", "framolfese/2WikiMultihopQA/data/validation-00000-of-00001.parquet"),
		musique(),
	}
	need := map[string]bool{}
	for i, qs := range tasks {
		var fresh []question
		left := *skip
		for _, q := range dataset.Sample(qs, 0, 130) {
			if key := metrics.Normalize(q.Text); !used[key] && len(fresh) < *pool {
				used[key] = true
				if left--; left >= 0 {
					continue
				}
				q.ID = *prefix + q.ID
				fresh = append(fresh, q)
				for _, t := range append(append([]string{}, q.Gold...), q.Other...) {
					need[t] = true
				}
			}
		}
		tasks[i] = fresh
	}
	text := articles(need, *workers)
	fmt.Printf("titles %d, found %d\n", len(need), len(text))

	heading := regexp.MustCompile(`\n{3,}`)
	files := map[string]*os.File{}
	check(os.MkdirAll(*outDir, 0o755))
	for _, qs := range tasks {
		kept, lost, long, noAnswer := 0, 0, 0, 0
		texts := make([]string, len(qs))
		for i, q := range qs {
			texts[i] = q.Text
		}
		for _, q := range qs {
			type doc struct{ title, text string }
			var docs []doc
			words, gold, missing := 0, "", false
			titles := append(append([]string{}, q.Gold...), q.Other...)
			if *fill {
				near := metrics.BM25(q.Text, texts)
				order := make([]int, len(qs))
				for i := range order {
					order[i] = i
				}
				sort.SliceStable(order, func(a, b int) bool { return near[order[a]] > near[order[b]] })
				for _, i := range order[:30] {
					titles = append(append(titles, qs[i].Gold...), qs[i].Other...)
				}
			}
			seen := map[string]bool{}
			for i, t := range titles {
				if seen[t] || words > *limit*97/100 && i >= len(q.Gold) {
					continue
				}
				seen[t] = true
				body, ok := text[t]
				n := len(strings.Fields(body))
				if i < len(q.Gold) {
					missing = missing || !ok
					gold += " " + body
				}
				if ok && (i < len(q.Gold) || words+n <= *limit) {
					docs, words = append(docs, doc{t, heading.ReplaceAllString(strings.TrimSpace(body), "\n\n")}), words+n
				}
			}
			hit := q.Answers[0] == "yes" || q.Answers[0] == "no"
			for _, a := range q.Answers {
				hit = hit || a != "" && strings.Contains(" "+metrics.Normalize(gold)+" ", " "+metrics.Normalize(a)+" ")
			}
			switch {
			case missing:
				lost++
				continue
			case words > *limit:
				long++
				continue
			case !hit:
				noAnswer++
				continue
			}
			seed := uint64(len(q.ID)*7919 + kept)
			rand.New(rand.NewPCG(seed, 130)).Shuffle(len(docs), func(i, j int) { docs[i], docs[j] = docs[j], docs[i] })
			var b strings.Builder
			for i, d := range docs {
				fmt.Fprintf(&b, "Passage %d:\n%s\n%s\n\n", i+1, d.title, d.text)
			}
			set := "sealed"
			if kept >= *sealed {
				set = fmt.Sprintf("a%d", (kept-*sealed) / *size + 1)
			}
			kept++
			if files[set] == nil {
				f, err := os.Create(filepath.Join(*outDir, set+".jsonl"))
				check(err)
				defer f.Close()
				files[set] = f
			}
			line, _ := json.Marshal(map[string]any{"_id": q.ID, "task": q.Task, "input": q.Text, "answers": q.Answers,
				"context": strings.TrimSpace(b.String()), "gold_titles": q.Gold, "words": words})
			files[set].Write(append(line, '\n'))
		}
		fmt.Printf("%s: kept %d, gold article missing %d, gold too long %d, answer not in the gold articles %d\n", qs[0].Task, kept, lost, long, noAnswer)
	}
}
