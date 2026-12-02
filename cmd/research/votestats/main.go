// Research statistics for the vote cache (the questions of research.md) from output/votedata.
//
//	go run ./cmd/research/votestats -tasks gsmsym,mmlupro
package main

import (
	"flag"
	"fmt"
	"log"
	"math"
	"math/rand/v2"
	"sort"
	"strings"

	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/output"
	"github.com/mikolajsemeniuk/inferenceoptimization/pkg/votecache"
)

// auc is the probability that a positive example has a higher score than a negative one.
func auc(score []float64, positive []bool) float64 {
	wins, pairs := 0.0, 0.0
	for i := range score {
		for j := range score {
			if positive[i] && !positive[j] {
				pairs++
				if score[i] > score[j] {
					wins++
				} else if score[i] == score[j] {
					wins += 0.5
				}
			}
		}
	}
	if pairs == 0 {
		return -1 // no data
	}
	return wins / pairs
}

func rate(part, total float64) float64 {
	if total == 0 {
		return -1 // no data
	}
	return part / total
}

// mode of the answers ("" answers, i.e. truncated runs, do not vote); ties go to the first.
func mode(answers []string) string {
	var e votecache.Entry
	for _, a := range answers {
		e.Vote(a, 0, false)
	}
	top, _, _ := e.Top()
	return top
}

type stats struct {
	Task      string `json:"task"`
	Variants  int    `json:"variants"`
	Classes   int    `json:"classes"`
	ThinkRuns int    `json:"think_runs"`
	Seeds     int    `json:"seeds"` // thinking runs per variant (minimum)

	// basics
	Accuracy          float64 `json:"accuracy"`            // one thinking run against gold
	AccuracyOriginal  float64 `json:"accuracy_original"`   // phrasing 0 only
	AccuracyParaphr   float64 `json:"accuracy_paraphrase"` // paraphrases only: shows whether paraphrasing broke problems
	AccuracyUnchecked float64 `json:"accuracy_unchecked"`  // paraphrases that failed the number check
	Truncated         float64 `json:"truncated"`           // share of thinking runs that hit the cap
	TruncatedTokens   float64 `json:"truncated_tokens"`    // their share of generated tokens
	Tokens            float64 `json:"tokens"`              // mean generated tokens of a thinking run

	// Q1: how often does the model change its mind
	DisagreeSeeds     float64 `json:"disagree_seeds"`      // two runs of the same text give different answers
	DisagreePhrasings float64 `json:"disagree_phrasings"`  // two runs of different phrasings of one problem
	DisagreeNearMiss  float64 `json:"disagree_near_miss"`  // two runs of different problems of one template (should be ~1)
	StableClasses     float64 `json:"stable_classes"`      // classes where every run agrees
	ModeAccuracy      float64 `json:"mode_accuracy"`       // modal answer of all runs of a class against gold
	SampleIsMode      float64 `json:"sample_is_mode"`      // one run equals the modal answer of its class
	UnstableModeRight float64 `json:"unstable_mode_right"` // mode accuracy on classes with disagreement
	UnstableRunRight  float64 `json:"unstable_run_right"`  // single-run accuracy on those classes

	// Q2 / Q5: voting, votes from seeds against votes from phrasings (Monte Carlo over the recorded runs)
	Vote3Seeds     float64 `json:"vote3_seeds"`     // majority of 3 runs of one phrasing
	Vote3Phrasings float64 `json:"vote3_phrasings"` // majority of 3 runs, each of another phrasing
	Vote5Class     float64 `json:"vote5_class"`     // majority of 5 runs of the class

	// Q3: cheap votes
	NoThinkAccuracy   float64 `json:"nothink_accuracy"`      // one no-thinking run (temperature 0.7)
	NoThinkTokens     float64 `json:"nothink_tokens"`        //
	NoThinkVote3      float64 `json:"nothink_vote3"`         // majority of 3 no-thinking runs of the class
	NoThinkModeAgrees float64 `json:"nothink_mode_agrees"`   // no-thinking class mode equals the thinking class mode
	Mixed1Plus3       float64 `json:"mixed_1think_3nothink"` // majority of 1 thinking + 3 no-thinking runs

	// Q4: can instability be predicted from one run
	AUCUnstableTokens  float64 `json:"auc_unstable_from_thinking_tokens"` // class has disagreement <- tokens of one run
	AUCUnstableLogprob float64 `json:"auc_unstable_from_nothink_logprob"` // <- 1 - probability of the greedy no-thinking answer token
	AUCWrongLogprob    float64 `json:"auc_nothink_wrong_from_logprob"`    // greedy no-thinking answer is wrong <- same signal
	AUCNeedThinking    float64 `json:"auc_need_thinking_from_logprob"`    // no-thinking wrong and thinking mode right <- same signal
	NeedThinking       float64 `json:"need_thinking"`                     // share of variants where that holds

	// Q6: telling noise from another problem by answers alone
	SameAnswerSame     float64 `json:"same_answer_given_same_class"` // P(two runs agree | same class, other phrasing)
	SameAnswerNearMiss float64 `json:"same_answer_given_near_miss"`  // P(two runs agree | other class of the template)

	// Q7: gate
	GatePairs       int     `json:"gate_pairs"`
	GateAcceptSame  float64 `json:"gate_accept_same"`      // paraphrases accepted
	GateAcceptNear  float64 `json:"gate_accept_near_miss"` // same template, other numbers accepted
	GateAcceptOther float64 `json:"gate_accept_other"`     // unrelated problems accepted
	SimSameP10      float64 `json:"similarity_same_p10"`
	SimNearMissP90  float64 `json:"similarity_near_miss_p90"`
	AUCSimilarity   float64 `json:"auc_similarity_same_vs_near_miss"`

	// Q10: cost memory
	TokenRankCorrSeeds     float64 `json:"token_corr_seeds"`         // log tokens, two runs of the same text
	TokenRankCorrPhrasings float64 `json:"token_corr_phrasings"`     // log tokens, runs of two phrasings
	AUCLongFromHistory     float64 `json:"auc_long_from_history"`    // run is in the top 10% of tokens <- tokens of a run of another phrasing
	NoThinkOnLongAccuracy  float64 `json:"nothink_accuracy_on_long"` // no-thinking accuracy on those long runs' variants
	ThinkOnLongAccuracy    float64 `json:"think_accuracy_on_long"`   // accuracy of the long runs themselves
}

func corr(x, y []float64) float64 {
	n := float64(len(x))
	if n == 0 {
		return -1 // no data
	}
	var mx, my float64
	for i := range x {
		mx, my = mx+x[i]/n, my+y[i]/n
	}
	var sxy, sxx, syy float64
	for i := range x {
		sxy, sxx, syy = sxy+(x[i]-mx)*(y[i]-my), sxx+(x[i]-mx)*(x[i]-mx), syy+(y[i]-my)*(y[i]-my)
	}
	return sxy / math.Sqrt(sxx*syy)
}

func analyse(task string) stats {
	w, err := votecache.Load("output/votedata/" + task + "/")
	if err != nil {
		log.Fatal(err)
	}
	s := stats{Task: task, Seeds: 1 << 30}
	rng := rand.New(rand.NewPCG(1, 1))
	classes := map[string][]int{}  // class -> variants with thinking runs
	problems := map[string][]int{} // template -> variants
	for i, v := range w.Variants {
		if n := len(w.Runs[i]["think"]); n > 0 {
			classes[v.Class], problems[v.Problem] = append(classes[v.Class], i), append(problems[v.Problem], i)
			s.Seeds, s.Variants = min(s.Seeds, n), s.Variants+1
		}
	}
	s.Classes = len(classes)
	right := func(i int, answer string) float64 {
		if answer != "" && answer == w.Gold[i] {
			return 1
		}
		return 0
	}

	// basics
	var acc, accO, accP, accU, nO, nP, nU, trunc, truncTok, tok float64
	for i, v := range w.Variants {
		for _, r := range w.Runs[i]["think"] {
			s.ThinkRuns++
			c := right(i, r.Answer)
			acc, tok = acc+c, tok+float64(r.CompletionTokens)
			if r.FinishReason == "length" {
				trunc, truncTok = trunc+1, truncTok+float64(r.CompletionTokens)
			}
			switch {
			case v.Phrasing == 0:
				accO, nO = accO+c, nO+1
			case !v.Checked:
				accU, nU = accU+c, nU+1
				fallthrough
			default:
				accP, nP = accP+c, nP+1
			}
		}
	}
	n := float64(s.ThinkRuns)
	s.Accuracy, s.AccuracyOriginal, s.AccuracyParaphr, s.AccuracyUnchecked = rate(acc, n), rate(accO, nO), rate(accP, nP), rate(accU, nU)
	s.Truncated, s.TruncatedTokens, s.Tokens = rate(trunc, n), rate(truncTok, tok), rate(tok, n)

	// Q1, Q6: pairs of runs
	var dS, nS, dP, nPh, dN, nN float64
	for _, vs := range problems {
		for _, i := range vs {
			for _, j := range vs {
				for a, ra := range w.Runs[i]["think"] {
					for b, rb := range w.Runs[j]["think"] {
						diff := 0.0
						if ra.Answer != rb.Answer || ra.Answer == "" {
							diff = 1
						}
						switch {
						case i == j && a < b:
							dS, nS = dS+diff, nS+1
						case i < j && w.Variants[i].Class == w.Variants[j].Class:
							dP, nPh = dP+diff, nPh+1
						case i < j && w.Variants[i].Class != w.Variants[j].Class:
							dN, nN = dN+diff, nN+1
						}
					}
				}
			}
		}
	}
	s.DisagreeSeeds, s.DisagreePhrasings, s.DisagreeNearMiss = rate(dS, nS), rate(dP, nPh), rate(dN, nN)
	s.SameAnswerSame, s.SameAnswerNearMiss = 1-s.DisagreePhrasings, 1-s.DisagreeNearMiss

	// class level
	unstable := map[string]bool{}
	var stable, modeRight, isMode, uMode, uRun, uRuns, uClasses float64
	for c, vs := range classes {
		var answers []string
		for _, i := range vs {
			for _, r := range w.Runs[i]["think"] {
				answers = append(answers, r.Answer)
			}
		}
		m := w.Mode[c]
		same := true
		for _, a := range answers {
			if a != answers[0] {
				same = false
			}
			if a == m {
				isMode++
			}
		}
		modeRight += right(vs[0], m)
		if same {
			stable++
			continue
		}
		unstable[c] = true
		uClasses, uMode = uClasses+1, uMode+right(vs[0], m)
		for _, a := range answers {
			uRun, uRuns = uRun+right(vs[0], a), uRuns+1
		}
	}
	nc := float64(len(classes))
	s.StableClasses, s.ModeAccuracy, s.SampleIsMode = rate(stable, nc), rate(modeRight, nc), rate(isMode, n)
	s.UnstableModeRight, s.UnstableRunRight = rate(uMode, uClasses), rate(uRun, uRuns)

	// Q2, Q5, Q3: voting by Monte Carlo
	draw := func(i int, m string) votecache.Run {
		runs := w.Runs[i][m]
		return runs[rng.IntN(len(runs))]
	}
	distinct := func(runs []votecache.Run, k int) []string { // k different recorded runs
		var out []string
		for _, p := range rng.Perm(len(runs))[:k] {
			out = append(out, runs[p].Answer)
		}
		return out
	}
	var v3s, n3s, v3p, n3p, v5, n5, nt, ntTok, ntN, nt3, nt3N, ntAgree, ntAgreeN, mix, mixN float64
	for range 200 {
		for c, vs := range classes {
			i := vs[rng.IntN(len(vs))]
			if runs := w.Runs[i]["think"]; len(runs) >= 3 {
				v3s, n3s = v3s+right(i, mode(distinct(runs, 3))), n3s+1
			}
			if len(vs) >= 3 {
				var a []string
				for _, p := range rng.Perm(len(vs))[:3] {
					a = append(a, draw(vs[p], "think").Answer)
				}
				v3p, n3p = v3p+right(i, mode(a)), n3p+1
			}
			var all, cheap []votecache.Run
			for _, j := range vs {
				all, cheap = append(all, w.Runs[j]["think"]...), append(cheap, w.Runs[j]["nothink"]...)
			}
			if len(all) >= 5 {
				v5, n5 = v5+right(i, mode(distinct(all, 5))), n5+1
			}
			if len(cheap) >= 3 {
				r := cheap[rng.IntN(len(cheap))]
				nt, ntTok, ntN = nt+right(i, r.Answer), ntTok+float64(r.CompletionTokens), ntN+1
				three := distinct(cheap, 3)
				nt3, nt3N = nt3+right(i, mode(three)), nt3N+1
				mix, mixN = mix+right(i, mode(append([]string{all[rng.IntN(len(all))].Answer}, three...))), mixN+1
				var every []string
				for _, r := range cheap {
					every = append(every, r.Answer)
				}
				if mode(every) == w.Mode[c] {
					ntAgree++
				}
				ntAgreeN++
			}
		}
	}
	s.Vote3Seeds, s.Vote3Phrasings, s.Vote5Class = rate(v3s, n3s), rate(v3p, n3p), rate(v5, n5)
	s.NoThinkAccuracy, s.NoThinkTokens, s.NoThinkVote3 = rate(nt, ntN), rate(ntTok, ntN), rate(nt3, nt3N)
	s.NoThinkModeAgrees, s.Mixed1Plus3 = rate(ntAgree, ntAgreeN), rate(mix, mixN)

	// Q4: signals of one run
	var sigTok, sigLp, sigLpWrong, sigLpNeed []float64
	var posTok, posLp, posWrong, posNeed []bool
	need := 0.0
	for i, v := range w.Variants {
		for _, r := range w.Runs[i]["think"] {
			sigTok, posTok = append(sigTok, float64(r.CompletionTokens)), append(posTok, unstable[v.Class])
		}
		for _, r := range w.Runs[i]["nothink0"] {
			doubt := 1.0 // 1 - probability of the token that carries the answer
			for k := len(r.Logprobs) - 1; k >= 0; k-- {
				if t := strings.TrimSpace(r.Logprobs[k].Token); t != "" && strings.Contains(r.Answer, strings.Trim(t, "*.$ ")) && strings.Trim(t, "*.$ ") != "" {
					doubt = 1 - math.Exp(r.Logprobs[k].Logprob)
					break
				}
			}
			wrong := right(i, r.Answer) == 0
			needs := wrong && right(i, w.Mode[v.Class]) == 1
			if needs {
				need++
			}
			sigLp, posLp = append(sigLp, doubt), append(posLp, unstable[v.Class])
			sigLpWrong, posWrong = append(sigLpWrong, doubt), append(posWrong, wrong)
			sigLpNeed, posNeed = append(sigLpNeed, doubt), append(posNeed, needs)
		}
	}
	s.AUCUnstableTokens, s.AUCUnstableLogprob = auc(sigTok, posTok), auc(sigLp, posLp)
	s.AUCWrongLogprob, s.AUCNeedThinking, s.NeedThinking = auc(sigLpWrong, posWrong), auc(sigLpNeed, posNeed), rate(need, float64(len(sigLpNeed)))

	// Q7: gate and similarity
	var simSame, simNear []float64
	var gs, ns, gn, nn, gother, nother float64
	for key, g := range w.Gates {
		q, c := w.Variants[key[0]], w.Variants[key[1]]
		yes := 0.0
		if g.Same {
			yes = 1
		}
		switch {
		case q.Class == c.Class:
			gs, ns, simSame = gs+yes, ns+1, append(simSame, float64(g.Similarity))
		case q.Problem == c.Problem:
			gn, nn, simNear = gn+yes, nn+1, append(simNear, float64(g.Similarity))
		default:
			gother, nother = gother+yes, nother+1
		}
	}
	s.GatePairs = len(w.Gates)
	s.GateAcceptSame, s.GateAcceptNear, s.GateAcceptOther = rate(gs, ns), rate(gn, nn), rate(gother, nother)
	sort.Float64s(simSame)
	sort.Float64s(simNear)
	if len(simSame) > 0 && len(simNear) > 0 {
		s.SimSameP10, s.SimNearMissP90 = simSame[len(simSame)/10], simNear[len(simNear)*9/10]
		all := append(append([]float64{}, simSame...), simNear...)
		pos := make([]bool, len(all))
		for i := range simSame {
			pos[i] = true
		}
		s.AUCSimilarity = auc(all, pos)
	}

	// Q10: cost memory
	var xs, ys, xp, yp, hist []float64
	var long []bool
	var all []float64
	for i := range w.Variants {
		for _, r := range w.Runs[i]["think"] {
			all = append(all, float64(r.CompletionTokens))
		}
	}
	sort.Float64s(all)
	var ntLong, thLong, nLong, nLongNT float64
	if len(all) > 0 {
		cut := all[len(all)*9/10]
		for _, vs := range classes {
			for _, i := range vs {
				runs := w.Runs[i]["think"]
				for a := range runs {
					for b := a + 1; b < len(runs); b++ {
						xs, ys = append(xs, math.Log(float64(runs[a].CompletionTokens))), append(ys, math.Log(float64(runs[b].CompletionTokens)))
					}
				}
				for _, j := range vs {
					if i == j {
						continue
					}
					for _, ra := range runs {
						rb := draw(j, "think")
						xp, yp = append(xp, math.Log(float64(ra.CompletionTokens))), append(yp, math.Log(float64(rb.CompletionTokens)))
						hist, long = append(hist, float64(rb.CompletionTokens)), append(long, float64(ra.CompletionTokens) >= cut)
					}
				}
				for _, r := range runs {
					if float64(r.CompletionTokens) >= cut {
						thLong, nLong = thLong+right(i, r.Answer), nLong+1
						if cheap := w.Runs[i]["nothink"]; len(cheap) > 0 {
							ntLong, nLongNT = ntLong+right(i, cheap[rng.IntN(len(cheap))].Answer), nLongNT+1
						}
					}
				}
			}
		}
	}
	s.TokenRankCorrSeeds, s.TokenRankCorrPhrasings, s.AUCLongFromHistory = corr(xs, ys), corr(xp, yp), auc(hist, long)
	s.NoThinkOnLongAccuracy, s.ThinkOnLongAccuracy = rate(ntLong, nLongNT), rate(thLong, nLong)
	return s
}

func main() {
	tasks := flag.String("tasks", "gsmsym,mmlupro", "comma-separated tasks")
	flag.Parse()
	var all []stats
	for _, task := range strings.Split(*tasks, ",") {
		s := analyse(task)
		all = append(all, s)
		fmt.Printf("%+v\n\n", s)
	}
	if err := output.JSON("output/votestats/summary.json", all); err != nil {
		log.Fatal(err)
	}
}
