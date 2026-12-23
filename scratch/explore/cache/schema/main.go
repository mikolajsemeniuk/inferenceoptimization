// Prints the parquet schema and row count of the vCache benchmark files.
package main

import (
	"fmt"
	"os"

	"github.com/parquet-go/parquet-go"
)

func main() {
	for _, n := range []string{"SemBenchmarkLmArena", "SemBenchmarkClassification", "SemBenchmarkSearchQueries"} {
		f, err := os.Open("datasets/vCache/" + n + "/train.parquet")
		if err != nil {
			panic(err)
		}
		st, _ := f.Stat()
		pf, err := parquet.OpenFile(f, st.Size())
		if err != nil {
			panic(err)
		}
		fmt.Println("==", n, "rows", pf.NumRows(), "rowgroups", len(pf.RowGroups()))
		for _, c := range pf.Schema().Fields() {
			fmt.Println("  ", c.Name(), c.Type())
		}
		f.Close()
	}
}
