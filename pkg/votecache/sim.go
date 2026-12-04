package votecache

import (
	"math/rand/v2"
	"sort"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/metrics"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/vcache"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/vector"
)

// World is the recorded data of one task: every policy is replayed on it, no model is called.
// A model call for a request is a random draw from the recorded runs of that request text.
type World struct {
	Variants []Variant
	Sim      [][]float32        // cosine similarity between variants
	Runs     []map[string][]Run // variant -> mode -> recorded runs
	Gates    map[[2]int]Gate    // (query, candidate) -> recorded verdict
	Mode     map[string]string  // class -> modal answer of all thinking runs
	Gold     []string           // variant -> gold answer in the extracted form
	index    map[string]int
}

// Load reads output/votedata/<task>/.
func Load(dir string) (World, error) {
	var w World
	var err error
	if w.Variants, err = dataset.JSONL[Variant](dir + "variants.jsonl"); err != nil {
		return w, err
	}
	embs, err := dataset.JSONL[Embedding](dir + "embeddings.jsonl")
	if err != nil {
		return w, err
	}
	runs, err := dataset.JSONL[Run](dir + "runs.jsonl")
	if err != nil {
		return w, err
	}
	gates, _ := dataset.JSONL[Gate](dir + "gate.jsonl")

	w.index = map[string]int{}
	for i, v := range w.Variants {
		w.index[v.ID] = i
		gold := v.Answers[0]
		if v.Kind == "number" {
			gold = metrics.LastNumber(gold)
		}
		w.Gold = append(w.Gold, gold)
	}
	vecs := make([][]float32, len(w.Variants))
	for _, e := range embs {
		vecs[w.index[e.ID]] = e.Vec
	}
	w.Sim = make([][]float32, len(vecs))
	for i := range vecs {
		w.Sim[i] = make([]float32, len(vecs))
		for j := range vecs {
			w.Sim[i][j] = vector.Dot(vecs[i], vecs[j])
		}
	}
	w.Runs = make([]map[string][]Run, len(w.Variants))
	for i := range w.Runs {
		w.Runs[i] = map[string][]Run{}
	}
	count := map[string]map[string]int{}
	for _, r := range runs {
		i, ok := w.index[r.Variant]
		if !ok || r.Error != "" {
			continue
		}
		if r.FinishReason == "length" {
			r.Answer = "" // a truncated run has no answer
		}
		w.Runs[i][r.Mode] = append(w.Runs[i][r.Mode], r)
		if r.Mode == "think" && r.Answer != "" {
			c := w.Variants[i].Class
			if count[c] == nil {
				count[c] = map[string]int{}
			}
			count[c][r.Answer]++
		}
	}
	w.Mode = map[string]string{}
	for c, votes := range count {
		answers := make([]string, 0, len(votes))
		for a := range votes {
			answers = append(answers, a)
		}
		sort.Slice(answers, func(i, j int) bool {
			return votes[answers[i]] > votes[answers[j]] || votes[answers[i]] == votes[answers[j]] && answers[i] < answers[j]
		})
		w.Mode[c] = answers[0]
	}
	w.Gates = map[[2]int]Gate{}
	for _, g := range gates {
		w.Gates[[2]int{w.index[g.Query], w.index[g.Candidate]}] = g
	}
	return w, nil
}

// Stream is a shuffled request stream in which every variant with thinking runs appears `repeats` times.
func (w World) Stream(repeats int, rng *rand.Rand) []int {
	var s []int
	for i := range w.Variants {
		if len(w.Runs[i]["think"]) > 0 {
			for range repeats {
				s = append(s, i)
			}
		}
	}
	rng.Shuffle(len(s), func(i, j int) { s[i], s[j] = s[j], s[i] })
	return s
}

// Step is what happened to one request.
type Step struct {
	Variant    string  `json:"variant"`
	Hit        bool    `json:"hit"`         // served without a model call
	Answer     string  `json:"answer"`      // what the user got
	Correct    bool    `json:"correct"`     // equals gold
	IsMode     bool    `json:"is_mode"`     // equals the model's modal answer for this problem
	WrongClass bool    `json:"wrong_class"` // served from an entry of another problem
	Calls      int     `json:"calls"`       // model calls made for this request
	Tokens     int     `json:"tokens"`      // tokens generated for this request
	GateCalls  int     `json:"gate_calls"`
	Seconds    float64 `json:"seconds"` // time of all calls made for this request
}

// env draws model calls and gate verdicts from the recorded data and counts their cost.
type env struct {
	w    World
	rng  *rand.Rand
	step *Step
}

func (e *env) call(variant int, mode string) Run {
	runs := e.w.Runs[variant][mode]
	if len(runs) == 0 {
		runs = e.w.Runs[variant]["think"]
	}
	r := runs[e.rng.IntN(len(runs))]
	e.step.Calls, e.step.Tokens, e.step.Seconds = e.step.Calls+1, e.step.Tokens+r.CompletionTokens, e.step.Seconds+r.Latency
	return r
}

// gate returns the recorded verdict; a pair that was never checked costs a call and counts as "no".
func (e *env) gate(query, candidate int) bool {
	g, ok := e.w.Gates[[2]int{query, candidate}]
	e.step.GateCalls++
	if !ok {
		e.step.Seconds += 0.5
		return false
	}
	e.step.Seconds += g.Latency
	return g.Same
}

// Policy answers one request and reports the class of the entry it served from ("" if none).
type Policy func(e *env, q int) (answer string, hit bool, servedClass string)

// Simulate replays the stream through a policy.
func Simulate(w World, stream []int, rng *rand.Rand, p Policy) []Step {
	steps := make([]Step, len(stream))
	e := &env{w: w, rng: rng}
	for i, q := range stream {
		s := &steps[i]
		e.step = s
		v := w.Variants[q]
		var class string
		s.Answer, s.Hit, class = p(e, q)
		s.Variant = v.ID
		s.Correct, s.IsMode = s.Answer != "" && s.Answer == w.Gold[q], s.Answer == w.Mode[v.Class]
		s.WrongClass = s.Hit && class != v.Class
	}
	return steps
}

// NoCache asks the model every time.
func NoCache() Policy {
	return func(e *env, q int) (string, bool, string) { return e.call(q, "think").Answer, false, "" }
}

type cached struct {
	variant int
	answer  string
	obs     []vcache.Observation
}

func nearest(w World, q int, entries []cached) (int, float32) {
	best, sim := -1, float32(-2)
	for i, c := range entries {
		if s := w.Sim[q][c.variant]; s > sim {
			best, sim = i, s
		}
	}
	return best, sim
}

// Static is the GPTCache policy: serve the nearest cached answer when similarity >= threshold.
func Static(w World, threshold float32) Policy {
	var entries []cached
	return func(e *env, q int) (string, bool, string) {
		if i, sim := nearest(w, q, entries); i >= 0 && sim >= threshold {
			return entries[i].answer, true, w.Variants[entries[i].variant].Class
		}
		r := e.call(q, "think")
		entries = append(entries, cached{variant: q, answer: r.Answer})
		return r.Answer, false, ""
	}
}

// retry is the simplest answer to a truncated run: ask again without thinking, in the same request.
func retry(e *env, q int) string {
	if r := e.call(q, "think"); r.Answer != "" {
		return r.Answer
	}
	return e.call(q, "nothink").Answer
}

// NoCacheRetry asks the model every time and retries a truncated run without thinking.
func NoCacheRetry() Policy {
	return func(e *env, q int) (string, bool, string) { return retry(e, q), false, "" }
}

// StaticRetry is Static with the retry, and it never caches an empty answer.
func StaticRetry(w World, threshold float32) Policy {
	var entries []cached
	return func(e *env, q int) (string, bool, string) {
		if i, sim := nearest(w, q, entries); i >= 0 && sim >= threshold {
			return entries[i].answer, true, w.Variants[entries[i].variant].Class
		}
		a := retry(e, q)
		if a != "" {
			entries = append(entries, cached{variant: q, answer: a})
		}
		return a, false, ""
	}
}

// majority of k fresh calls (k=1: a single call). Ties go to the first answer seen.
func sample(e *env, q, k int) string {
	var entry Entry
	for range k {
		r := e.call(q, "think")
		entry.Vote(r.Answer, 0, false)
	}
	answer, _, _ := entry.Top()
	return answer
}

// VCache is the vCache verified policy with error bound delta. On a miss the fresh answer is
// compared with the cached one: equal answers of the same problem count as "reusable". (vCache
// compares full responses, so answers of unrelated problems never look equal; the same is
// granted here.) votes > 1 gives the baseline "vCache with self-consistency on every miss".
func VCache(w World, delta float64, votes int, rng *rand.Rand) Policy {
	var entries []cached
	return func(e *env, q int) (string, bool, string) {
		i, sim := nearest(w, q, entries)
		if i < 0 {
			a := sample(e, q, votes)
			entries = append(entries, cached{q, a, []vcache.Observation{{Similarity: 0, Reusable: false}, {Similarity: 1, Reusable: true}}})
			return a, false, ""
		}
		c := &entries[i]
		s := float64(int(sim*1000+0.5)) / 1000
		if tHat, gamma, varT, ok := vcache.Fit(c.obs); ok && rng.Float64() > vcache.Tau(s, tHat, gamma, varT, delta) {
			return c.answer, true, w.Variants[c.variant].Class
		}
		a := sample(e, q, votes)
		reusable := a == c.answer && w.Variants[q].Problem == w.Variants[c.variant].Problem
		c.obs = append(c.obs, vcache.Observation{Similarity: s, Reusable: reusable})
		if !reusable {
			entries = append(entries, cached{q, a, []vcache.Observation{{Similarity: 0, Reusable: false}, {Similarity: 1, Reusable: true}}})
		}
		return a, false, ""
	}
}

// Options of the vote cache; the zero value of a switch is the ablation without that part.
type Options struct {
	Delta      float64 // tolerated probability that a served answer is not the model's modal answer
	Gate       bool    // match a request to an entry with SameProblem; false: similarity >= Threshold
	Threshold  float32 // similarity floor for gate candidates, or the match rule without the gate
	Candidates int     // entries tried by the gate per request
	Votes      bool    // false: an entry is trusted after its first answer (a plain cache behind the gate)
	CostMemory bool    // entries that hit the generation cap get their next votes without thinking
}

// VoteCache is the policy of this package.
func VoteCache(w World, o Options) Policy {
	type slot struct {
		Entry
		class string
	}
	var entries []*slot
	owner := map[int]int{} // variant -> entry
	noise, sinceFit := Uniform(), 0

	match := func(e *env, q int) int {
		if i, ok := owner[q]; ok {
			return i
		}
		type cand struct {
			entry int
			sim   float32
			via   int
		}
		best := map[int]cand{}
		for v, i := range owner {
			if s := w.Sim[q][v]; s >= o.Threshold && s > best[i].sim {
				best[i] = cand{i, s, v}
			}
		}
		cands := make([]cand, 0, len(best))
		for _, c := range best {
			cands = append(cands, c)
		}
		sort.Slice(cands, func(i, j int) bool {
			return cands[i].sim > cands[j].sim || cands[i].sim == cands[j].sim && cands[i].via < cands[j].via
		})
		if !o.Gate {
			if len(cands) > 0 {
				return cands[0].entry
			}
			return -1
		}
		for _, c := range cands[:min(o.Candidates, len(cands))] {
			if e.gate(q, c.via) {
				return c.entry
			}
		}
		return -1
	}

	return func(e *env, q int) (string, bool, string) {
		i := match(e, q)
		if i < 0 {
			entries = append(entries, &slot{class: w.Variants[q].Class})
			i = len(entries) - 1
		}
		s := entries[i]
		if _, known := owner[q]; !known {
			owner[q], s.Phrasings = i, append(s.Phrasings, w.Variants[q].ID)
		}
		if _, top, _ := s.Top(); top > 0 && (!o.Votes || s.Trusted(noise, o.Delta)) {
			answer, _, _ := s.Top()
			return answer, true, s.class
		}
		mode := "think"
		if o.CostMemory && s.SkipThinking() {
			mode = "nothink"
		}
		r := e.call(q, mode)
		s.Vote(r.Answer, r.CompletionTokens, r.FinishReason == "length")
		if sinceFit++; o.Votes && sinceFit >= 10 {
			tallies := make([][2]int, len(entries))
			for k, x := range entries {
				tallies[k] = x.Tally()
			}
			noise, sinceFit = Fit(tallies), 0
		}
		if answer, top, _ := s.Top(); top > 0 {
			return answer, false, ""
		}
		return r.Answer, false, ""
	}
}

// Result summarises one simulation.
type Result struct {
	Requests   int     `json:"requests"`
	HitRate    float64 `json:"hit_rate"`
	Accuracy   float64 `json:"accuracy"`         // served answers equal to gold
	ModeError  float64 `json:"mode_error"`       // served answers that are not the model's modal answer
	WrongClass float64 `json:"wrong_class_hits"` // hits served from another problem / requests
	Calls      float64 `json:"calls_per_request"`
	Tokens     float64 `json:"tokens_per_request"` // generated tokens
	GateCalls  float64 `json:"gate_calls_per_request"`
	Seconds    float64 `json:"seconds_per_request"`
}

// Summarize aggregates steps.
func Summarize(steps []Step) Result {
	n := float64(max(len(steps), 1))
	r := Result{Requests: len(steps)}
	for _, s := range steps {
		if s.Hit {
			r.HitRate++
		}
		if s.Correct {
			r.Accuracy++
		}
		if !s.IsMode {
			r.ModeError++
		}
		if s.WrongClass {
			r.WrongClass++
		}
		r.Calls, r.Tokens, r.GateCalls, r.Seconds = r.Calls+float64(s.Calls), r.Tokens+float64(s.Tokens), r.GateCalls+float64(s.GateCalls), r.Seconds+s.Seconds
	}
	r.HitRate, r.Accuracy, r.ModeError, r.WrongClass = r.HitRate/n, r.Accuracy/n, r.ModeError/n, r.WrongClass/n
	r.Calls, r.Tokens, r.GateCalls, r.Seconds = r.Calls/n, r.Tokens/n, r.GateCalls/n, r.Seconds/n
	return r
}
