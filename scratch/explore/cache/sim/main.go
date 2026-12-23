// Policy simulations on a vCache stream with the repo's simulator (semanticcache.Simulate) and the repo's vCache
// maths (vcache.Fit, vcache.Tau). Class labels can be replaced by the corrected ones from twins.py.
//
// Usage: go run ./scratch/explore/cache/sim <stream> <labels: orig|norm|norm_or_knn> <metadir> <embdir> <outdir> <policy>...
// policy = name:key=value,...   keys:
//
//	delta   vCache error target (required)
//	floor   never serve below this similarity (0 = off)
//	robust  a "not reusable" verdict at similarity >= robust is treated as verifier noise: not learned, not inserted (0 = off)
//	pool    1 = entries with too few observations fall back to a global threshold learned online from ALL entries'
//	        observations (smallest T whose pooled error upper bound is <= pdelta)
//	pdelta  error target of the pooled rule (default = delta)
//	n       use only the first n requests
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/rand/v2"
	"os"
	"sort"
	"strconv"
	"strings"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/semanticcache"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/vcache"
)

func round3(x float64) float64 { return math.Round(x*1000) / 1000 }

type cfg struct {
	name                         string
	delta, floor, robust, pdelta float64
	pool                         bool
	n                            int
}

type pooled struct {
	s   []float64
	pos []bool
	t   float64 // current global threshold (2 = never serve)
	at  int
}

// update recomputes the global threshold: the lowest T such that the pooled observations with similarity >= T
// have a 95% Wilson upper error bound <= delta (needs at least 30 observations above T).
func (p *pooled) update(delta float64) {
	idx := make([]int, len(p.s))
	for i := range idx {
		idx[i] = i
	}
	sort.Slice(idx, func(a, b int) bool { return p.s[idx[a]] > p.s[idx[b]] })
	n, neg := 0.0, 0.0
	p.t = 2
	for k := 0; k < len(idx); k++ {
		n++
		if !p.pos[idx[k]] {
			neg++
		}
		if k+1 < len(idx) && p.s[idx[k+1]] == p.s[idx[k]] {
			continue
		}
		if n >= 30 {
			ph, z := neg/n, 1.96
			up := (ph + z*z/(2*n) + z*math.Sqrt(ph*(1-ph)/n+z*z/(4*n*n))) / (1 + z*z/n)
			if up <= delta {
				p.t = p.s[idx[k]]
			}
		}
	}
	p.at = len(p.s)
}

func policy(c cfg, rng *rand.Rand) (semanticcache.Decide, semanticcache.Learn) {
	var observations [][]vcache.Observation
	entry := func(i int) []vcache.Observation {
		for len(observations) <= i {
			observations = append(observations, []vcache.Observation{{Similarity: 0, Reusable: false}, {Similarity: 1, Reusable: true}})
		}
		return observations[i]
	}
	pl := &pooled{t: 2}
	decide := func(e int, sim float32) (bool, float64) {
		s := round3(float64(sim))
		if s < c.floor {
			return false, 0
		}
		tHat, gamma, varT, ok := vcache.Fit(entry(e))
		if ok {
			tau := vcache.Tau(s, tHat, gamma, varT, c.delta)
			return rng.Float64() > tau, 1 - tau
		}
		if c.pool && s >= pl.t {
			return true, 2 // 2 marks a hit served by the pooled rule
		}
		return false, 0
	}
	learn := func(e int, sim float32, reusable bool) bool {
		s := round3(float64(sim))
		if !reusable && c.robust > 0 && s >= c.robust {
			return false
		}
		entry(e)
		observations[e] = append(observations[e], vcache.Observation{Similarity: s, Reusable: reusable})
		if c.pool {
			pl.s, pl.pos = append(pl.s, s), append(pl.pos, reusable)
			if len(pl.s) >= 200 && len(pl.s)-pl.at >= max(100, pl.at/20) {
				pl.update(c.pdelta)
			}
		}
		return !reusable
	}
	return decide, learn
}

func main() {
	name, merge, metadir, embdir, outdir := os.Args[1], os.Args[2], os.Args[3], os.Args[4], os.Args[5]
	key := map[string]string{"lmarena": "ID_Set", "search": "id_set"}[name]
	var mm map[string]map[string]int
	if merge != "orig" {
		b, err := os.ReadFile(metadir + "/" + name + ".merged.json")
		if err != nil {
			panic(err)
		}
		json.Unmarshal(b, &mm)
	}
	mf, _ := os.Open(metadir + "/" + name + ".meta.jsonl")
	sc := bufio.NewScanner(mf)
	sc.Buffer(make([]byte, 1<<20), 1<<26)
	var qs []semanticcache.Query
	for sc.Scan() {
		var r map[string]any
		json.Unmarshal(sc.Bytes(), &r)
		cl := int(r[key].(float64))
		if merge != "orig" {
			cl = mm[merge][strconv.Itoa(cl)]
		}
		qs = append(qs, semanticcache.Query{ID: int(r["id"].(float64)), Class: cl})
	}
	raw, err := os.ReadFile(embdir + "/" + name + ".emb_gte.f32")
	if err != nil {
		panic(err)
	}
	dim := len(raw) / 4 / len(qs)
	for i := range qs {
		v := make([]float32, dim)
		for d := range v {
			v[d] = math.Float32frombits(binary.LittleEndian.Uint32(raw[(i*dim+d)*4:]))
		}
		qs[i].Vec = v
	}
	raw = nil
	for _, a := range os.Args[6:] {
		c := cfg{}
		parts := strings.SplitN(a, ":", 2)
		c.name = parts[0]
		for _, kv := range strings.Split(parts[1], ",") {
			p := strings.SplitN(kv, "=", 2)
			x, _ := strconv.ParseFloat(p[1], 64)
			switch p[0] {
			case "delta":
				c.delta = x
			case "floor":
				c.floor = x
			case "robust":
				c.robust = x
			case "pool":
				c.pool = x > 0
			case "pdelta":
				c.pdelta = x
			case "n":
				c.n = int(x)
			}
		}
		if c.pdelta == 0 {
			c.pdelta = c.delta
		}
		q := qs
		if c.n > 0 && c.n < len(q) {
			q = q[:c.n]
		}
		decide, learn := policy(c, rand.New(rand.NewPCG(1, 1)))
		steps := semanticcache.Simulate(q, decide, learn)
		r := semanticcache.Summarize(steps)
		fmt.Printf("%s labels=%s %s hit %.4f error %.4f cache %d\n", name, merge, a, r.HitRate, r.ErrorRate, r.CacheSize)
		f, _ := os.Create(fmt.Sprintf("%s/%s.%s.%s.jsonl", outdir, name, merge, c.name))
		w := bufio.NewWriter(f)
		b2i := func(b bool) int {
			if b {
				return 1
			}
			return 0
		}
		for _, s := range steps {
			fmt.Fprintf(w, "[%d,%d,%.4f,%d,%d,%d,%.4f]\n", s.Index, s.Neighbor, s.Similarity, b2i(s.Hit), b2i(s.Reusable), b2i(s.Added), s.Confidence)
		}
		w.Flush()
		f.Close()
	}
}
