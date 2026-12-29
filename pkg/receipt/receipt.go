// Package receipt answers a question about a long document of many articles without an embedding
// model and without thinking. The model first sees a card: the opening of EVERY article. When its
// answer stands in the card (the receipt) it is served; otherwise the passages closest to the
// question and the model's own steps are appended to the same prefix and it answers again.
// The check is a safe stop only because the card omits no article (search loop, round 141).
package receipt

import (
	"context"
	"fmt"
	"math"
	"regexp"
	"slices"
	"sort"
	"strings"
	"unicode"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/llm"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/promptcompress"
)

// CharsPerToken converts token budgets to characters (English text, Qwen3 tokenizer).
const CharsPerToken = 4.4

const formPrompt = `Split this question into 2 or 3 short sub-questions that have to be answered one after another. Mark every unknown with a letter, for example: "director of film X = A; A was born in = ?". Do not guess any answer and do not name anything that is not in the question. Write one line only.

Question: %s`

const tersePrompt = `Answer the question based on the passages above. First write one line that starts with "Reasoning: " with 2 or 3 very short steps that state only the facts from the passages that lead to the answer. Then write one last line that starts with "Answer: " followed by only the answer, without any other words.

Question: %s`

var (
	passage = regexp.MustCompile(`(?m)^Passage \d+:\n`)
	parens  = regexp.MustCompile(`\(.*?\)`)
	the     = regexp.MustCompile(`\b(a|an|the)\b`)
	word    = regexp.MustCompile(`[a-z0-9]+`)
	missing = regexp.MustCompile(`(?i)not (mention|provid|specif|stat|found|given|contain|available|include)|no (information|mention)|unknown|cannot be determined|doesn't|does not`)
)

// Article is one titled section of the document.
type Article struct {
	Title string
	Body  []rune
}

// Articles splits a document of the form "Passage 1:\n<title>\n<text>...".
func Articles(document string) []Article {
	parts := passage.Split(document, -1)
	if len(parts) > 1 {
		parts = parts[1:]
	}
	out := make([]Article, len(parts))
	for i, p := range parts {
		title, body, _ := strings.Cut(strings.Trim(p, "\n"), "\n")
		out[i] = Article{title, []rune(body)}
	}
	return out
}

func norm(s string) string {
	s = strings.Map(func(r rune) rune {
		if unicode.IsLetter(r) || unicode.IsNumber(r) || unicode.IsSpace(r) {
			return r
		}
		return -1
	}, strings.ToLower(s))
	return strings.Join(strings.Fields(the.ReplaceAllString(s, " ")), " ")
}

// holds reports whether the normalised phrase stands in the normalised text as whole words.
func holds(text, phrase string) bool {
	return phrase != "" && strings.Contains(" "+text+" ", " "+phrase+" ")
}

// cut keeps the first n characters, ending at a space.
func cut(x []rune, n int) []rune {
	if len(x) <= n {
		return x
	}
	for i := n - 1; i >= 0; i-- {
		if x[i] == ' ' {
			return x[:i]
		}
	}
	return x[:n]
}

func size(s string) int { return len([]rune(s)) }

func bm25(query string, documents []string) []float64 {
	words := func(s string) []string { return word.FindAllString(strings.ToLower(s), -1) }
	tf, df, length, total := make([]map[string]int, len(documents)), map[string]int{}, make([]int, len(documents)), 0
	for i, d := range documents {
		tf[i] = map[string]int{}
		for _, w := range words(d) {
			tf[i][w]++
			length[i]++
		}
		for w := range tf[i] {
			df[w]++
		}
		total += length[i]
	}
	terms := words(query)
	slices.Sort(terms)
	terms = slices.Compact(terms)
	scores, n, mean := make([]float64, len(documents)), float64(len(documents)), float64(total)/float64(max(len(documents), 1))
	for i := range documents {
		for _, w := range terms {
			if f := float64(tf[i][w]); f > 0 {
				scores[i] += math.Log(1+(n-float64(df[w])+.5)/(float64(df[w])+.5)) * f * 2.5 / (f + 1.5*(.25+.75*float64(length[i])/mean))
			}
		}
	}
	return scores
}

// Linked marks the articles named in the question (or the best one by BM25), the articles they
// mention by title and the articles that mention them.
func Linked(articles []Article, question string) []bool {
	n := len(articles)
	title, text, docs := make([]string, n), make([]string, n), make([]string, n)
	for i, a := range articles {
		title[i], text[i] = norm(parens.ReplaceAllString(a.Title, "")), norm(string(a.Body))
		docs[i] = a.Title + " " + a.Title + " " + string(cut(a.Body, 1200))
	}
	seed, any := make([]bool, n), false
	q := norm(question)
	for i := range articles {
		seed[i] = holds(q, title[i])
		any = any || seed[i]
	}
	if !any && n > 0 {
		s := bm25(question, docs)
		seed[slices.Index(s, slices.Max(s))] = true
	}
	out := slices.Clone(seed)
	for i := range articles {
		for j := range articles {
			if seed[i] && (holds(text[i], title[j]) || holds(text[j], title[i])) {
				out[j] = true
			}
		}
	}
	return out
}

// Card returns the title and the opening of every article within the token budget, and the
// number of characters shown of each. Linked articles get linkedWeight times the length;
// short articles give back what they do not need. No article is dropped.
func Card(articles []Article, question string, tokens int, linkedWeight float64) (string, []int) {
	n := len(articles)
	weight, need := make([]float64, n), make([]float64, n)
	linked := make([]bool, n)
	if linkedWeight != 1 {
		linked = Linked(articles, question)
	}
	open := map[int]bool{}
	for i, a := range articles {
		weight[i], need[i], open[i] = 1, float64(size(a.Title)+len(a.Body)+2), true
		if linked[i] {
			weight[i] = linkedWeight
		}
	}
	left, share := float64(tokens)*CharsPerToken, make([]float64, n)
	for len(open) > 0 {
		sum := 0.
		for i := range open {
			sum += weight[i]
		}
		var full []int
		for i := range open {
			if share[i] = left * weight[i] / sum; need[i] <= share[i] {
				full = append(full, i)
			}
		}
		if len(full) == 0 {
			break
		}
		for _, i := range full {
			share[i] = need[i]
			left -= need[i]
			delete(open, i)
		}
	}
	shown, parts := make([]int, n), make([]string, n)
	for i, a := range articles {
		opening := cut(a.Body, int(max(60, share[i]-float64(size(a.Title))-2)))
		shown[i], parts[i] = len(opening), a.Title+"\n"+string(opening)
	}
	return strings.Join(parts, "\n\n"), shown
}

// More returns the passages behind the openings that match the query best, with their titles.
func More(articles []Article, shown []int, query string, tokens int) string {
	var owner []int
	var passages, titled []string
	for i, a := range articles {
		for _, c := range promptcompress.Chunks(string(a.Body[shown[i]:]), 100) {
			if size(c) > 30 {
				owner, passages, titled = append(owner, i), append(passages, c), append(titled, a.Title+"\n"+c)
			}
		}
	}
	scores, order := bm25(query, titled), make([]int, len(passages))
	for i := range order {
		order[i] = i
	}
	sort.SliceStable(order, func(a, b int) bool { return scores[order[a]] > scores[order[b]] })
	left, got := float64(tokens)*CharsPerToken, map[int][]int{}
	for _, j := range order {
		cost := float64(size(passages[j]) + 1)
		if len(got[owner[j]]) == 0 {
			cost += float64(size(articles[owner[j]].Title) + 2)
		}
		if cost <= left {
			left -= cost
			got[owner[j]] = append(got[owner[j]], j)
		}
	}
	var out []string
	for i, a := range articles {
		if len(got[i]) == 0 {
			continue
		}
		slices.Sort(got[i])
		lines := []string{a.Title}
		for _, j := range got[i] {
			lines = append(lines, passages[j])
		}
		out = append(out, strings.Join(lines, "\n"))
	}
	return strings.Join(out, "\n\n")
}

// Final is the text after the last "Answer:".
func Final(output string) string {
	i := strings.LastIndex(output, "Answer:")
	if i < 0 {
		return output
	}
	answer, _, _ := strings.Cut(strings.TrimSpace(output[i+len("Answer:"):]), "\n")
	return answer
}

// Has is the receipt: the answer stands word for word in the text the model has read. Yes and no
// are exempt; an output that says the fact is missing has no receipt.
func Has(output, text string) bool {
	if missing.MatchString(output) {
		return false
	}
	answer := norm(Final(output))
	return answer == "yes" || answer == "no" || holds(norm(text), answer)
}

// Config of the method; Default is what was confirmed.
type Config struct {
	CardTokens, MoreTokens int
	LinkedWeight           float64
	Form                   bool // write sub-questions first
	Stop                   bool // serve an answer that has a receipt (false = always read more)
}

// Default is the recipe of round 141.
var Default = Config{CardTokens: 900, MoreTokens: 700, LinkedWeight: 3, Form: true, Stop: true}

// Result is the last response, with the cost of all calls.
type Result struct {
	llm.Response
	Stopped                          bool
	Calls, ReadTokens, WrittenTokens int
}

// Answer runs the method on the server at base. slot pins all calls of one question to one server
// slot, so that the second answer reuses the first prompt.
func Answer(ctx context.Context, base string, slot int, question, document string, c Config) (Result, error) {
	var out Result
	ask := func(prompt string, limit int) (string, error) {
		extra := llm.Think(false)
		extra["cache_prompt"], extra["id_slot"] = true, slot
		res, err := llm.Chat(ctx, base, llm.Request{Messages: llm.User(prompt), MaxTokens: limit, Seed: 1, Extra: extra})
		out.Response = res
		out.Calls, out.ReadTokens, out.WrittenTokens = out.Calls+1, out.ReadTokens+res.PromptTokens-res.CachedTokens, out.WrittenTokens+res.CompletionTokens
		return res.Content, err
	}
	form, steps := "", ""
	if c.Form {
		line, err := ask(fmt.Sprintf(formPrompt, question), 80)
		if err != nil {
			return out, err
		}
		form, _, _ = strings.Cut(line, "\n")
		steps = "\nSteps to fill in: " + form
	}
	articles := Articles(document)
	card, shown := Card(articles, question, c.CardTokens, c.LinkedWeight)
	prefix, end := "Question: "+question+steps+"\n\n"+card, "\n\n"+fmt.Sprintf(tersePrompt, question)+steps
	first, err := ask(prefix+end, 400)
	if err != nil {
		return out, err
	}
	if c.Stop && Has(first, card) {
		out.Stopped = true
		return out, nil
	}
	query := question + " " + form + " " + strings.NewReplacer("Reasoning:", " ", "Answer:", " ").Replace(first)
	_, err = ask(prefix+"\n\n"+More(articles, shown, query, c.MoreTokens)+end, 400)
	return out, err
}
