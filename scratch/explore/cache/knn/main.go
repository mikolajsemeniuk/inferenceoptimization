// Causal nearest neighbours on a vCache stream (exact, brute force).
// For request i it writes the K most similar EARLIER requests
//
//	"all": among every earlier request (a cache that stores everything)
//	"can": among the "canonical cache" C = requests whose nearest entry in C had a different class
//	       (what vCache stores when it never serves a wrong hit)
//
// plus "add": whether i joined C.
// Usage: go run ./scratch/explore/cache/knn <name> <metadir> <embdir> <K>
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
	"sync"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/metrics"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/vector"
)

type nb struct {
	J int
	S float32
}

type top struct {
	k int
	h []nb // sorted descending
}

func (t *top) push(x nb) {
	if len(t.h) == t.k && x.S <= t.h[len(t.h)-1].S {
		return
	}
	pos := sort.Search(len(t.h), func(i int) bool { return t.h[i].S < x.S })
	if len(t.h) < t.k {
		t.h = append(t.h, nb{})
	}
	copy(t.h[pos+1:], t.h[pos:])
	t.h[pos] = x
}

func main() {
	name, metadir, embdir := os.Args[1], os.Args[2], os.Args[3]
	K, _ := strconv.Atoi(os.Args[4])
	// classes
	mf, _ := os.Open(metadir + "/" + name + ".meta.jsonl")
	sc := bufio.NewScanner(mf)
	sc.Buffer(make([]byte, 1<<20), 1<<26)
	var class []int
	labels := map[string]int{}
	for sc.Scan() {
		var r map[string]any
		json.Unmarshal(sc.Bytes(), &r)
		switch name {
		case "lmarena":
			class = append(class, int(r["ID_Set"].(float64)))
		case "search":
			class = append(class, int(r["id_set"].(float64)))
		default:
			l := metrics.Normalize(r["response_llama_3_8b"].(string))
			if _, ok := labels[l]; !ok {
				labels[l] = len(labels)
			}
			class = append(class, labels[l])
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
	fmt.Fprintln(os.Stderr, name, "n", n, "dim", dim, "labels", len(labels))
	inC := make([]bool, n)
	out, _ := os.Create(metadir + "/" + name + ".knn.jsonl")
	w := bufio.NewWriterSize(out, 1<<20)
	workers := runtime.NumCPU()
	type res struct{ all, can top }
	for i := 0; i < n; i++ {
		wk := min(workers, i/256+1)
		rs := make([]res, wk)
		var wg sync.WaitGroup
		q := vecs[i]
		for g := 0; g < wk; g++ {
			wg.Add(1)
			go func(g int) {
				defer wg.Done()
				r := res{top{k: K}, top{k: K}}
				for j := g * i / wk; j < (g+1)*i/wk; j++ {
					s := vector.Dot(q, vecs[j])
					r.all.push(nb{j, s})
					if inC[j] {
						r.can.push(nb{j, s})
					}
				}
				rs[g] = r
			}(g)
		}
		wg.Wait()
		all, can := top{k: K}, top{k: K}
		for _, r := range rs {
			for _, x := range r.all.h {
				all.push(x)
			}
			for _, x := range r.can.h {
				can.push(x)
			}
		}
		add := len(can.h) == 0 || class[can.h[0].J] != class[i]
		inC[i] = add
		fmt.Fprintf(w, `{"i":%d,"c":%d,"add":%v,"all":[`, i, class[i], add)
		for k, x := range all.h {
			if k > 0 {
				w.WriteByte(',')
			}
			fmt.Fprintf(w, "[%d,%.4f]", x.J, x.S)
		}
		w.WriteString(`],"can":[`)
		for k, x := range can.h {
			if k > 0 {
				w.WriteByte(',')
			}
			fmt.Fprintf(w, "[%d,%.4f]", x.J, x.S)
		}
		w.WriteString("]}\n")
		if i%10000 == 0 {
			fmt.Fprintln(os.Stderr, "at", i)
		}
	}
	w.Flush()
	out.Close()
}
