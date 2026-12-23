// "Margin cache" simulation: serve the nearest cache entry when it is clearly closer than the nearest COMPETING
// entry (s1 - s2 >= g), instead of thresholding the absolute similarity or learning a threshold per entry.
//
//	mode second: s2 = similarity of the second nearest cache entry (needs no labels at all)
//	mode group : s2 = similarity of the nearest entry that is not known to be equivalent to the nearest one.
//	             Equivalence between entries is learned on misses only: the fresh answer is compared with the K
//	             nearest cached answers (in the benchmark: same class id), equivalent entries are linked.
//
// Cache insertion is vCache's: a missed request is stored when the nearest entry could not answer it.
// A wrong hit = served entry of another class; counted with the original labels and with the corrected ones
// (classes sharing an identical normalised prompt merged, <stream>.merged.json). The policy only sees original labels.
//
// Two optional safeguards, both paid in model calls:
//
//	probation k: an entry may serve only after k requests that landed on it were sent to the model and compared
//	             (this is how competing entries - near misses, twin classes - get into the cache at all;
//	             without it a wrong hit is never noticed, the competitor is never stored and the error repeats)
//	eps        : a share eps of would-be hits is sent to the model anyway (exploration)
//
// Usage: go run ./scratch/explore/cache/margin <stream> <metadir> <embdir> <out.jsonl> mode:g:floor[:probation[:eps]] ...
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/rand/v2"
	"os"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/vector"
)

type nb struct {
	j int
	s float32
}

func topk(q []float32, store [][]float32, k int) []nb {
	workers := min(runtime.NumCPU(), len(store)/256+1)
	parts := make([][]nb, workers)
	var wg sync.WaitGroup
	for w := range workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			h := make([]nb, 0, k+1)
			for i := w * len(store) / workers; i < (w+1)*len(store)/workers; i++ {
				s := vector.Dot(q, store[i])
				if len(h) < k || s > h[len(h)-1].s {
					pos := sort.Search(len(h), func(x int) bool { return h[x].s < s })
					h = append(h, nb{})
					copy(h[pos+1:], h[pos:])
					h[pos] = nb{i, s}
					if len(h) > k {
						h = h[:k]
					}
				}
			}
			parts[w] = h
		}()
	}
	wg.Wait()
	var all []nb
	for _, p := range parts {
		all = append(all, p...)
	}
	sort.Slice(all, func(a, b int) bool { return all[a].s > all[b].s })
	if len(all) > k {
		all = all[:k]
	}
	return all
}

func main() {
	name, metadir, embdir, outpath := os.Args[1], os.Args[2], os.Args[3], os.Args[4]
	key := map[string]string{"lmarena": "ID_Set", "search": "id_set"}[name]
	var mm map[string]map[string]int
	if b, err := os.ReadFile(metadir + "/" + name + ".merged.json"); err == nil {
		json.Unmarshal(b, &mm)
	}
	mf, _ := os.Open(metadir + "/" + name + ".meta.jsonl")
	sc := bufio.NewScanner(mf)
	sc.Buffer(make([]byte, 1<<20), 1<<26)
	var class, mclass []int
	for sc.Scan() {
		var r map[string]any
		json.Unmarshal(sc.Bytes(), &r)
		c := int(r[key].(float64))
		class = append(class, c)
		if mm != nil {
			mclass = append(mclass, mm["norm"][strconv.Itoa(c)])
		} else {
			mclass = append(mclass, c)
		}
	}
	n := len(class)
	raw, err := os.ReadFile(embdir + "/" + name + ".emb_gte.f32")
	if err != nil {
		panic(err)
	}
	dim := len(raw) / 4 / n
	vecs := make([][]float32, n)
	for i := range vecs {
		v := make([]float32, dim)
		for d := range v {
			v[d] = math.Float32frombits(binary.LittleEndian.Uint32(raw[(i*dim+d)*4:]))
		}
		vecs[i] = v
	}
	raw = nil
	out, _ := os.OpenFile(outpath, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	defer out.Close()
	const K = 8
	for _, a := range os.Args[5:] {
		p := strings.Split(a, ":")
		mode := p[0]
		g, _ := strconv.ParseFloat(p[1], 64)
		floor, _ := strconv.ParseFloat(p[2], 64)
		var sw *bufio.Writer
		probation, eps := 0, 0.0
		if len(p) > 3 {
			probation, _ = strconv.Atoi(p[3])
		}
		if len(p) > 4 {
			eps, _ = strconv.ParseFloat(p[4], 64)
		}
		rng := rand.New(rand.NewPCG(1, 1))
		var seen []int // entry -> verified requests that landed on it
		var store [][]float32
		var owner, parent []int
		var find func(int) int
		find = func(x int) int {
			for parent[x] != x {
				parent[x] = parent[parent[x]]
				x = parent[x]
			}
			return x
		}
		type agg struct{ n, hits, wrong, wrongM, reusable int }
		_ = bufio.NewWriter
		var all, h2 agg
		for i := 0; i < n; i++ {
			nbs := topk(vecs[i], store, K)
			hit, reusable, s1, s2 := false, false, float32(0), float32(0)
			nei := -1
			if len(nbs) > 0 {
				e1 := nbs[0]
				nei = owner[e1.j]
				s1 = e1.s
				reusable = class[nei] == class[i]
				if mode == "second" {
					if len(nbs) > 1 {
						s2 = nbs[1].s
					}
				} else {
					found := false
					for _, x := range nbs[1:] {
						if find(x.j) != find(e1.j) {
							s2, found = x.s, true
							break
						}
					}
					if !found && len(nbs) == K {
						s2 = nbs[K-1].s // every listed entry is equivalent: the competitor is at most this close
					}
				}
				hit = float64(s1-s2) >= g && float64(s1) >= floor && len(store) >= 2 && seen[e1.j] >= probation
				if hit && eps > 0 && rng.Float64() < eps {
					hit = false
				}
			}
			for _, t := range []*agg{&all, &h2} {
				if t == &h2 && i < n/2 {
					continue
				}
				t.n++
				if reusable {
					t.reusable++
				}
				if hit {
					t.hits++
					if !reusable {
						t.wrong++
					}
					if mclass[nei] != mclass[i] {
						t.wrongM++
					}
				}
			}
			added := false
			if !hit {
				if len(nbs) > 0 {
					seen[nbs[0].j]++
				}
				var eq []int
				if mode == "group" {
					for _, x := range nbs {
						if class[owner[x.j]] == class[i] {
							eq = append(eq, x.j)
						}
					}
					for _, e := range eq[min(1, len(eq)):] {
						parent[find(e)] = find(eq[0])
					}
				}
				if !reusable {
					store, owner, parent, seen = append(store, vecs[i]), append(owner, i), append(parent, len(parent)), append(seen, 0)
					added = true
					if len(eq) > 0 {
						parent[len(parent)-1] = find(eq[0])
					}
				}
			}
			if sw != nil {
				b := func(x bool) int {
					if x {
						return 1
					}
					return 0
				}
				fmt.Fprintf(sw, "[%d,%d,%.4f,%.4f,%d,%d,%d]\n", i, nei, s1, s2, b(hit), b(reusable), b(added))
			}
		}
		for lab, t := range map[string]agg{"all": all, "half2": h2} {
			line := fmt.Sprintf(`{"stream":"%s","policy":"%s","subset":"%s","n":%d,"hits":%d,"wrong":%d,"wrong_merged":%d,"hit_rate":%.4f,"error_rate":%.5f,"error_rate_merged":%.5f,"reusable":%d,"cache_size":%d}`,
				name, a, lab, t.n, t.hits, t.wrong, t.wrongM, float64(t.hits)/float64(t.n), float64(t.wrong)/float64(t.n), float64(t.wrongM)/float64(t.n), t.reusable, len(store))
			fmt.Fprintln(out, line)
			fmt.Println(line)
		}
	}
}
