// Package votecache is a semantic cache for a model that changes its mind.
//
// A reasoning model samples its answer, so the same question gets different answers on
// different runs. Existing caches store the first sample as the truth and read every later
// disagreement as "these are different questions". Here a cache entry is a record:
//
//   - the phrasings that were recognised as the same problem
//   - a tally of the answers the model gave to them (votes)
//   - what the answers cost, and whether a run hit the generation cap
//
// The entry serves the majority answer, and only once the tally is trusted: the probability
// that its top answer is the model's modal answer must be at least 1-delta. That probability
// comes from a noise model of the whole cache (how often does a vote miss the mode?), corrected
// by the entry's own votes. Stable workloads are trusted after one vote, unstable entries keep
// collecting votes, and the votes are calls the cache has to make anyway.
package votecache

import "math"

// grid of p = probability that one vote equals the modal answer of its problem.
var grid = []float64{0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 0.999}

// Noise is the cache-wide belief about p: one weight per grid value.
type Noise []float64

// Uniform is the belief before any votes were seen.
func Uniform() Noise {
	n := make(Noise, len(grid))
	for i := range n {
		n[i] = 1 / float64(len(grid))
	}
	return n
}

// likelihood of a tally with top count a and b other votes, given p: either the top answer is
// the mode (votes hit it with p) or it is not (the binary simplification lumps all other
// answers into one alternative, which overstates the chance of a wrong top: conservative).
func likelihood(p float64, a, b int) (topIsMode, topIsNot float64) {
	return math.Pow(p, float64(a)) * math.Pow(1-p, float64(b)), math.Pow(1-p, float64(a)) * math.Pow(p, float64(b))
}

// Fit estimates the cache-wide noise from the tallies of all entries (top count, other votes)
// by expectation-maximisation over the grid.
func Fit(tallies [][2]int) Noise {
	noise := Uniform()
	for range 30 {
		next := make(Noise, len(grid))
		total := 0.0
		for _, t := range tallies {
			if t[0]+t[1] < 2 {
				continue // a single vote says nothing about noise
			}
			post := make([]float64, len(grid))
			sum := 0.0
			for i, p := range grid {
				yes, no := likelihood(p, t[0], t[1])
				post[i] = noise[i] * (yes + no)
				sum += post[i]
			}
			for i := range post {
				next[i] += post[i] / sum
			}
			total++
		}
		if total == 0 {
			return noise
		}
		for i := range next {
			next[i] = (next[i] + 1/float64(len(grid))) / (total + 1) // one pseudo-entry keeps every weight positive
		}
		noise = next
	}
	return noise
}

// Confidence is the probability that the top answer of a tally is the modal answer.
func Confidence(noise Noise, top, others int) float64 {
	if top == 0 {
		return 0
	}
	yes, all := 0.0, 0.0
	for i, p := range grid {
		y, n := likelihood(p, top, others)
		yes, all = yes+noise[i]*y, all+noise[i]*(y+n)
	}
	return yes / all
}

// Entry is one problem in the cache.
type Entry struct {
	Phrasings []string       // request ids recognised as this problem
	Votes     map[string]int // answer -> count
	Order     []string       // answers in order of first appearance (ties go to the earliest)
	Calls     int            // model calls spent on this entry
	Runaways  int            // calls that hit the generation cap without an answer
	Tokens    int            // generated tokens spent on this entry
}

// Vote adds one sampled answer. An empty answer (truncated run) is a cost, not a vote.
func (e *Entry) Vote(answer string, tokens int, runaway bool) {
	e.Calls, e.Tokens = e.Calls+1, e.Tokens+tokens
	if runaway {
		e.Runaways++
	}
	if answer == "" {
		return
	}
	if e.Votes == nil {
		e.Votes = map[string]int{}
	}
	if e.Votes[answer] == 0 {
		e.Order = append(e.Order, answer)
	}
	e.Votes[answer]++
}

// Top returns the majority answer, its count and the number of other votes.
func (e *Entry) Top() (answer string, top, others int) {
	total := 0
	for _, a := range e.Order {
		total += e.Votes[a]
		if e.Votes[a] > top {
			answer, top = a, e.Votes[a]
		}
	}
	return answer, top, total - top
}

// Tally is the entry's (top, others) pair for Fit.
func (e *Entry) Tally() [2]int {
	_, top, others := e.Top()
	return [2]int{top, others}
}

// Trusted says whether the entry may be served without asking the model.
func (e *Entry) Trusted(noise Noise, delta float64) bool {
	_, top, others := e.Top()
	return Confidence(noise, top, others) >= 1-delta
}

// SkipThinking says whether the next vote for this entry should come from a no-thinking call:
// the entry has already burnt the generation cap, and history predicts it will again.
func (e *Entry) SkipThinking() bool { return e.Runaways > 0 }
