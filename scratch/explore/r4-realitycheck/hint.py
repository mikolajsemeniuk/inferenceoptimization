# Cache hint (a cached paraphrase with its answer put in the prompt, thinking off) against the fixed arms of the same run.
# Conditional on a cache hit: the cached answer was produced earlier by a full thinking run that is NOT charged here.
import json, sys
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck")
import lib
from lib import *
res = {}
for t in ("gsm8k", "mmlupro"):
    A = lambda tag, mode: {i: (r["score"], call_cost("Q8", r)) for i, r in load(f"cachehint/plain/{tag}/{mode}/{t}.jsonl").items()}
    fixed = {"nohint-nothink": A("nohint-nothink", "nothink"), "nohint-think": A("nohint-think", "think")}
    pol = {"hint-qa-nothink (cache hit)": A("hint-qa-nothink", "nothink"), "hint-qat-nothink (cache hit)": A("hint-qat-nothink", "nothink"),
           "hint-qa-think256 (cache hit)": A("hint-qa-think256", "think"), "wrong-qa-nothink (false hit)": A("wrong-qa-nothink", "nothink"),
           "wrong-qa-think256 (false hit)": A("wrong-qa-think256", "think")}
    ids = sorted(set.intersection(*[set(a) for a in list(fixed.values()) + list(pol.values())]))
    res[t] = lib.evaluate(f"cache hint / {t}", ids, {"same-run fixed": fixed}, pol, {}, B=1000)
lib.dump("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/hint.json", res)
