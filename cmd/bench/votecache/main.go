// Benchmark: vote cache against no cache, a static-threshold cache and vCache on the recorded
// research stream (output/votedata, see cmd/research/votedata). No model is called: a model call
// is a draw from the recorded runs of the request, so every policy sees the same noisy model.
//
//	go run ./cmd/bench/votecache -tasks gsmsym,mmlupro -repeats 3
package main

import (
	"flag"
	"fmt"
	"log"
	"math"
	"math/rand/v2"
	"strings"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/output"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/votecache"
)

type row struct {
	Task    string  `json:"task"`
	Repeats int     `json:"repeats"` // times each request text appears in the stream
	Streams int     `json:"streams"` // shuffles averaged
	Policy  string  `json:"policy"`
	Param   float64 `json:"param"` // threshold or delta
	votecache.Result
	AccuracySD float64 `json:"accuracy_sd"` // across streams
	TokensSD   float64 `json:"tokens_sd"`
}

type spec struct {
	name  string
	param float64
	make  func(w votecache.World, rng *rand.Rand) votecache.Policy
}

func specs() []spec {
	out := []spec{{"nocache", 0, func(votecache.World, *rand.Rand) votecache.Policy { return votecache.NoCache() }}}
	for _, t := range []float64{0.80, 0.90, 0.95, 0.97, 0.99, 1} {
		out = append(out, spec{"static", t, func(w votecache.World, _ *rand.Rand) votecache.Policy { return votecache.Static(w, float32(t)-1e-6) }})
	}
	out = append(out, spec{"nocache-retry", 0, func(votecache.World, *rand.Rand) votecache.Policy { return votecache.NoCacheRetry() }})
	for _, t := range []float64{0.90, 0.95, 0.97, 0.99} {
		out = append(out, spec{"static-retry", t, func(w votecache.World, _ *rand.Rand) votecache.Policy { return votecache.StaticRetry(w, float32(t)-1e-6) }})
	}
	for _, d := range []float64{0.01, 0.03, 0.05, 0.10} {
		out = append(out, spec{"vcache", d, func(w votecache.World, rng *rand.Rand) votecache.Policy { return votecache.VCache(w, d, 1, rng) }})
	}
	for _, d := range []float64{0.01, 0.03, 0.05, 0.10} {
		out = append(out, spec{"vcache-sc3", d, func(w votecache.World, rng *rand.Rand) votecache.Policy { return votecache.VCache(w, d, 3, rng) }})
	}
	base := votecache.Options{Gate: true, Threshold: 0.6, Candidates: 3, Votes: true, CostMemory: true}
	vote := func(name string, d float64, change func(*votecache.Options)) spec {
		o := base
		o.Delta = d
		change(&o)
		return spec{name, d, func(w votecache.World, _ *rand.Rand) votecache.Policy { return votecache.VoteCache(w, o) }}
	}
	out = append(out, vote("gate-only", 0, func(o *votecache.Options) { o.Votes = false }))
	for _, d := range []float64{0.01, 0.03, 0.05, 0.10, 0.20} {
		out = append(out, vote("votecache", d, func(*votecache.Options) {}))
	}
	out = append(out, vote("gate-only-nocostmemory", 0, func(o *votecache.Options) { o.Votes, o.CostMemory = false, false }))
	for _, d := range []float64{0.01, 0.05} {
		out = append(out, vote("votecache-nocostmemory", d, func(o *votecache.Options) { o.CostMemory = false }))
	}
	out = append(out, vote("votecache-nogate", 0.05, func(o *votecache.Options) { o.Gate, o.Threshold = false, 0.95 }))
	return out
}

func main() {
	tasks := flag.String("tasks", "gsmsym,mmlupro", "comma-separated tasks")
	repeats := flag.String("repeats", "1,3", "comma-separated: times each request text appears in the stream")
	streams := flag.Int("streams", 20, "shuffled streams to average")
	flag.Parse()

	var rows []row
	for _, task := range strings.Split(*tasks, ",") {
		w, err := votecache.Load("output/votedata/" + task + "/")
		if err != nil {
			log.Fatal(err)
		}
		for _, rep := range strings.Split(*repeats, ",") {
			var r int
			fmt.Sscan(rep, &r)
			fmt.Printf("\n%s, each request text %d time(s)\n%-24s %6s %6s %8s %8s %8s %7s %8s %6s %7s\n", task, r, "policy", "param", "hit", "accuracy", "+-", "not-mode", "wrong", "tokens", "calls", "seconds")
			for _, s := range specs() {
				var acc, tok []float64
				var sum votecache.Result
				var steps []votecache.Step
				for i := range *streams {
					rng := rand.New(rand.NewPCG(uint64(i+1), 7))
					steps = votecache.Simulate(w, w.Stream(r, rng), rng, s.make(w, rng))
					x := votecache.Summarize(steps)
					acc, tok = append(acc, x.Accuracy), append(tok, x.Tokens)
					sum.Requests = x.Requests
					sum.HitRate, sum.Accuracy, sum.ModeError, sum.WrongClass = sum.HitRate+x.HitRate, sum.Accuracy+x.Accuracy, sum.ModeError+x.ModeError, sum.WrongClass+x.WrongClass
					sum.Calls, sum.Tokens, sum.GateCalls, sum.Seconds = sum.Calls+x.Calls, sum.Tokens+x.Tokens, sum.GateCalls+x.GateCalls, sum.Seconds+x.Seconds
				}
				n := float64(*streams)
				sum.HitRate, sum.Accuracy, sum.ModeError, sum.WrongClass = sum.HitRate/n, sum.Accuracy/n, sum.ModeError/n, sum.WrongClass/n
				sum.Calls, sum.Tokens, sum.GateCalls, sum.Seconds = sum.Calls/n, sum.Tokens/n, sum.GateCalls/n, sum.Seconds/n
				sd := func(v []float64, mean float64) float64 {
					t := 0.0
					for _, x := range v {
						t += (x - mean) * (x - mean)
					}
					return math.Sqrt(t / float64(len(v)))
				}
				rw := row{task, r, *streams, s.name, s.param, sum, sd(acc, sum.Accuracy), sd(tok, sum.Tokens)}
				rows = append(rows, rw)
				fmt.Printf("%-24s %6.2f %6.3f %8.4f %8.4f %8.4f %7.4f %8.0f %6.3f %7.1f\n", s.name, s.param, sum.HitRate, sum.Accuracy, rw.AccuracySD, sum.ModeError, sum.WrongClass, sum.Tokens, sum.Calls, sum.Seconds)
				if err := output.JSONL(fmt.Sprintf("output/votecache/%s/steps-r%d-%s-%.2f.jsonl", task, r, s.name, s.param), steps); err != nil {
					log.Fatal(err)
				}
			}
		}
	}
	if err := output.JSON("output/votecache/summary.json", rows); err != nil {
		log.Fatal(err)
	}
}
