// Dumps the vCache benchmark parquet files column by column:
//
//	<out>/<name>.meta.jsonl  one row per request (text truncated, all scalar columns, both recorded responses)
//	<embdir>/<name>.<embcol>.f32  unit-length embeddings, row-major float32 little endian
//
// Usage: go run ./scratch/explore/cache/dump <name> <outdir> <embdir> [embcol ...]
// name: lmarena | classification | search
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"math/big"
	"os"
	"strconv"
	"strings"

	"github.com/parquet-go/parquet-go"
)

var files = map[string]string{
	"lmarena":        "datasets/vCache/SemBenchmarkLmArena/train.parquet",
	"classification": "datasets/vCache/SemBenchmarkClassification/train.parquet",
	"search":         "datasets/vCache/SemBenchmarkSearchQueries/train.parquet",
}

// column streams every value of one leaf column to fn.
func column(pf *parquet.File, name string, fn func(row int, v parquet.Value)) {
	idx := -1
	for i, c := range pf.Schema().Fields() {
		if c.Name() == name {
			idx = i
		}
	}
	if idx < 0 {
		panic("no column " + name)
	}
	row := 0
	for _, rg := range pf.RowGroups() {
		pages := rg.ColumnChunks()[idx].Pages()
		for {
			p, err := pages.ReadPage()
			if err == io.EOF {
				break
			}
			if err != nil {
				panic(err)
			}
			vr := p.Values()
			buf := make([]parquet.Value, 256)
			for {
				n, err := vr.ReadValues(buf)
				for _, v := range buf[:n] {
					fn(row, v)
					row++
				}
				if err != nil {
					break
				}
			}
			parquet.Release(p)
		}
		pages.Close()
	}
}

func number(v parquet.Value, scale int) float64 {
	switch v.Kind() {
	case parquet.Double:
		return v.Double()
	case parquet.Float:
		return float64(v.Float())
	case parquet.Int64:
		return float64(v.Int64()) / math.Pow(10, float64(scale))
	case parquet.Int32:
		return float64(v.Int32()) / math.Pow(10, float64(scale))
	case parquet.FixedLenByteArray, parquet.ByteArray:
		b := v.ByteArray()
		x := new(big.Int).SetBytes(b)
		if len(b) > 0 && b[0]&0x80 != 0 {
			x.Sub(x, new(big.Int).Lsh(big.NewInt(1), uint(8*len(b))))
		}
		f, _ := new(big.Float).SetInt(x).Float64()
		return f / math.Pow(10, float64(scale))
	}
	return math.NaN()
}

func trunc(s string, n int) string {
	r := []rune(s)
	if len(r) <= n {
		return s
	}
	return string(r[:n])
}

func main() {
	name, outdir, embdir := os.Args[1], os.Args[2], os.Args[3]
	f, err := os.Open(files[name])
	if err != nil {
		panic(err)
	}
	st, _ := f.Stat()
	pf, err := parquet.OpenFile(f, st.Size())
	if err != nil {
		panic(err)
	}
	n := int(pf.NumRows())
	rows := make([]map[string]any, n)
	for i := range rows {
		rows[i] = map[string]any{"i": i}
	}
	scales := map[string]int{}
	for _, c := range pf.Schema().Fields() {
		t := c.Type().String()
		if strings.HasPrefix(t, "DECIMAL(") {
			s, _ := strconv.Atoi(strings.TrimSuffix(t[strings.Index(t, ",")+1:], ")"))
			scales[c.Name()] = s
		}
	}
	for _, c := range pf.Schema().Fields() {
		cn := c.Name()
		switch {
		case strings.HasPrefix(cn, "emb_") && !strings.HasSuffix(cn, "_lat"):
			continue
		case strings.HasSuffix(cn, "_lat"):
			column(pf, cn, func(r int, v parquet.Value) { rows[r][cn] = math.Round(number(v, scales[cn])*1e5) / 1e5 })
		case cn == "prompt":
			column(pf, cn, func(r int, v parquet.Value) {
				s := v.String()
				rows[r]["plen"] = len([]rune(s))
				rows[r]["prompt"] = trunc(s, 1500)
			})
		case strings.HasPrefix(cn, "response_"):
			column(pf, cn, func(r int, v parquet.Value) {
				s := v.String()
				rows[r][cn+"_len"] = len([]rune(s))
				rows[r][cn] = trunc(s, 300)
			})
		default:
			column(pf, cn, func(r int, v parquet.Value) {
				switch v.Kind() {
				case parquet.Int64:
					rows[r][cn] = v.Int64()
				case parquet.Int32:
					rows[r][cn] = v.Int32()
				default:
					rows[r][cn] = trunc(v.String(), 200)
				}
			})
		}
		fmt.Fprintln(os.Stderr, "done", cn)
	}
	out, _ := os.Create(outdir + "/" + name + ".meta.jsonl")
	w := bufio.NewWriterSize(out, 1<<20)
	enc := json.NewEncoder(w)
	enc.SetEscapeHTML(false)
	for _, r := range rows {
		enc.Encode(r)
	}
	w.Flush()
	out.Close()

	for _, ec := range os.Args[4:] {
		eo, _ := os.Create(embdir + "/" + name + "." + ec + ".f32")
		ew := bufio.NewWriterSize(eo, 1<<22)
		dim := 0
		column(pf, ec, func(r int, v parquet.Value) {
			fields := strings.FieldsFunc(v.String(), func(c rune) bool { return c == '[' || c == ']' || c == ',' || c == ' ' || c == '\n' })
			vec := make([]float32, len(fields))
			var norm float64
			for i, s := range fields {
				x, _ := strconv.ParseFloat(s, 32)
				vec[i] = float32(x)
				norm += x * x
			}
			norm = math.Sqrt(norm)
			if dim == 0 {
				dim = len(vec)
			}
			if len(vec) != dim {
				panic(fmt.Sprint("dim mismatch row ", r, len(vec), dim))
			}
			for i := range vec {
				vec[i] = float32(float64(vec[i]) / norm)
			}
			binary.Write(ew, binary.LittleEndian, vec)
		})
		ew.Flush()
		eo.Close()
		fmt.Fprintln(os.Stderr, "emb", ec, "dim", dim)
	}
}
