package votecache

import (
	"context"
	"strings"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/llm"
)

// Variant is one request text of the research stream.
type Variant struct {
	ID       string   `json:"id"`
	Task     string   `json:"task"`
	Kind     string   `json:"kind"`     // number | choice (how the answer is extracted)
	Problem  string   `json:"problem"`  // template: variants of one problem look alike
	Class    string   `json:"class"`    // variants of one class have the same answer
	Phrasing int      `json:"phrasing"` // 0 = original, 1.. = paraphrases
	Checked  bool     `json:"checked"`  // paraphrase passed the automatic check
	Text     string   `json:"text"`
	Answers  []string `json:"answers"`
}

// Run is one sampled answer of the model to a variant.
type Run struct {
	Variant string  `json:"variant"`
	Mode    string  `json:"mode"` // think | nothink0 | nothink
	Seed    int     `json:"seed"`
	Answer  string  `json:"answer"` // extracted final answer
	Score   float64 `json:"score"`  // against gold
	Error   string  `json:"error,omitempty"`
	llm.Response
}

// Embedding of a variant text (unit length).
type Embedding struct {
	ID  string    `json:"id"`
	Vec []float32 `json:"vec"`
}

// Gate is one recorded answer of SameProblem.
type Gate struct {
	Query            string  `json:"query"`
	Candidate        string  `json:"candidate"`
	Similarity       float32 `json:"similarity"`
	Same             bool    `json:"same"`  // the model's verdict
	Truth            bool    `json:"truth"` // same class
	Raw              string  `json:"raw"`
	Latency          float64 `json:"latency_s"`
	PromptTokens     int     `json:"prompt_tokens"`
	CompletionTokens int     `json:"completion_tokens"`
}

// SameProblem asks the serving model, thinking off, whether a new request is a cached request
// reworded. Similarity cannot decide this: a changed number moves the embedding less than a paraphrase.
func SameProblem(ctx context.Context, base, question, cached string) (bool, llm.Response, error) {
	prompt := "Are the two problems below the same problem, only reworded? They are the same only if every number, quantity, name, condition and the question asked are equivalent, so that the correct answer must be identical.\n\nProblem A:\n" +
		cached + "\n\nProblem B:\n" + question + "\n\nReply with one word: yes or no."
	res, err := llm.Chat(ctx, base, llm.Request{Messages: llm.User(prompt), MaxTokens: 4, Extra: llm.Think(false)})
	return strings.HasPrefix(strings.ToLower(strings.TrimSpace(res.Content)), "yes"), res, err
}
