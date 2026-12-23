// "Consensus cache" simulation on the Classification stream (answers are short labels, so two cached answers can
// be compared exactly). A request is served from the cache when at least C of its K nearest cached requests gave
// the same answer and the K-th neighbour is at similarity >= T; the majority answer is served. Otherwise the model
// (recorded llama-3-8b answer) is called and the request is stored. No per-entry learning, no verification calls.
// Reported: hit rate, "error" as vCache defines it (served answer != the model's own answer), and agreement of the
// served answer / of the model's own answer with a stronger model (llama-3-70b) on the served requests.
//
// Usage: go run ./scratch/explore/cache/knnvote <metadir> <embdir> <out.jsonl> K:C:T[:self] ...
//
//	self = also store served requests with the voted answer (label propagation)
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/metrics"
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
			var h []nb
			for i := w * len(store) / workers; i < (w+1)*len(store)/workers; i++ {
				s := vector.Dot(q, store[i])
				if len(h) < k || s > h[len(h)-1].s {
					h = append(h, nb{i, s})
					sort.Slice(h, func(a, b int) bool { return h[a].s > h[b].s })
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
	metadir, embdir, outpath := os.Args[1], os.Args[2], os.Args[3]
	mf, _ := os.Open(metadir + "/classification.meta.jsonl")
	sc := bufio.NewScanner(mf)
	sc.Buffer(make([]byte, 1<<20), 1<<26)
	var own, ref, ds []string
	for sc.Scan() {
		var r map[string]any
		json.Unmarshal(sc.Bytes(), &r)
		own = append(own, metrics.Normalize(r["response_llama_3_8b"].(string)))
		ref = append(ref, metrics.Normalize(r["response_llama_3_70b"].(string)))
		ds = append(ds, r["dataset_name"].(string))
	}
	n := len(own)
	raw, err := os.ReadFile(embdir + "/classification.emb_gte.f32")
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
	for _, a := range os.Args[4:] {
		p := strings.Split(a, ":")
		K, _ := strconv.Atoi(p[0])
		C, _ := strconv.Atoi(p[1])
		T, _ := strconv.ParseFloat(p[2], 64)
		self := len(p) > 3
		var store [][]float32
		var ans []string
		type agg struct{ n, hits, wrong, cacheRef, ownRef, sysRef, modelRef int }
		tot := map[string]*agg{"all": {}, "half2": {}}
		for i := 0; i < n; i++ {
			keys := []string{"all", ds[i]}
			if i >= n/2 {
				keys = append(keys, "half2")
			}
			for _, k := range keys {
				if tot[k] == nil {
					tot[k] = &agg{}
				}
			}
			served := ""
			if len(store) >= K {
				nbs := topk(vecs[i], store, K)
				cnt := map[string]int{}
				best, bc := "", 0
				for _, x := range nbs {
					cnt[ans[x.j]]++
					if cnt[ans[x.j]] > bc {
						best, bc = ans[x.j], cnt[ans[x.j]]
					}
				}
				if bc >= C && float64(nbs[len(nbs)-1].s) >= T {
					served = best
				}
			}
			for _, k := range keys {
				t := tot[k]
				t.n++
				if own[i] == ref[i] {
					t.modelRef++
				}
				if served != "" {
					t.hits++
					if served != own[i] {
						t.wrong++
					}
					if served == ref[i] {
						t.cacheRef++
						t.sysRef++
					}
					if own[i] == ref[i] {
						t.ownRef++
					}
				} else if own[i] == ref[i] {
					t.sysRef++
				}
			}
			if served == "" {
				store, ans = append(store, vecs[i]), append(ans, own[i])
			} else if self {
				store, ans = append(store, vecs[i]), append(ans, served)
			}
		}
		for k, t := range tot {
			line := fmt.Sprintf(`{"policy":"%s","subset":"%s","n":%d,"hits":%d,"wrong":%d,"hit_rate":%.4f,"error_rate":%.4f,"served_cache_eq_70b":%d,"served_model_eq_70b":%d,"system_eq_70b":%d,"model_eq_70b":%d,"cache_size":%d}`,
				a, k, t.n, t.hits, t.wrong, float64(t.hits)/float64(t.n), float64(t.wrong)/float64(t.n), t.cacheRef, t.ownRef, t.sysRef, t.modelRef, len(store))
			fmt.Fprintln(out, line)
			if k == "all" || k == "half2" {
				fmt.Println(line)
			}
		}
	}
}
