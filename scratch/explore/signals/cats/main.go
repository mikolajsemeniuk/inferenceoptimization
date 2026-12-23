// Dumps MMLU-Pro question_id -> category / src / number of options as JSONL (the Python side has no parquet reader).
// go run ./scratch/explore/signals/cats > scratch/explore/signals/mmlupro_cats.jsonl
package main

import (
	"encoding/json"
	"fmt"
	"os"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/dataset"
)

func main() {
	rows, err := dataset.Parquet[struct {
		ID       int64    `parquet:"question_id"`
		Options  []string `parquet:"options,list"`
		Answer   string   `parquet:"answer"`
		Category string   `parquet:"category"`
		Src      string   `parquet:"src"`
	}](dataset.Root + "TIGER-Lab/MMLU-Pro/data/test-00000-of-00001.parquet")
	if err != nil {
		panic(err)
	}
	enc := json.NewEncoder(os.Stdout)
	for _, r := range rows {
		enc.Encode(map[string]any{"id": fmt.Sprint("mmlupro-", r.ID), "category": r.Category, "src": r.Src, "options": len(r.Options), "answer": r.Answer})
	}
}
