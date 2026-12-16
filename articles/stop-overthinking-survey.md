# Stop Overthinking: A Survey on Efficient Reasoning for Large Language Models

- **Authors:** Yang Sui, Yu-Neng Chuang, Guanchu Wang, Jiamu Zhang, Tianyi Zhang, Jiayi Yuan, Hongyi Liu, Andrew Wen, Shaochen Zhong, Na Zou, Hanjie Chen, Xia Hu (Rice University; University of Houston)
- **Year / venue:** 2025; arXiv preprint 2503.16419 (v1 March 20, v4 August 21, 2025). No venue is stated in the PDF.
- **Link:** https://arxiv.org/pdf/2503.16419
- **Repository:** https://github.com/Eclipsess/Awesome-Efficient-Reasoning-LLMs
- **Type:** survey (33 pages, 250 references). It runs no experiments of its own.

## Problem and core idea
Reasoning models (OpenAI o1, DeepSeek-R1, QwQ) gain accuracy from long chain-of-thought (CoT), but "overthink": redundant steps raise cost and latency, can exceed token budgets, and sometimes introduce errors. "Efficient reasoning" means shortening the generated reasoning while keeping accuracy. The authors separate it from model compression (quantization, KV cache compression), which shrinks the model rather than the reasoning.

Illustration (Figure 4, tested March 2025): "Which is larger, 0.9 or 0.11?" costs DeepSeek-R1 602 words / 42 s and QwQ-32B 616 words / 19 s. The paper also cites o1 at $60 per 1M generated tokens. Smaller reasoning models are said to be especially verbose.

## Taxonomy and methods

### 1. Model-based: RL with length rewards
A length term is added to the accuracy and format rewards (PG, PPO, SimPO, GRPO).
- **Arora & Zanette ("Training language models to reason efficiently"):** policy gradient with reward 1[y_pred = y_GT] * (1 - alpha * f(L(y_pred))). DeepSeek-R1-Distill-Qwen-1.5B/7B; GSM8K, MATH-500, AIME-2024.
- **L1:** appends "Think for N tokens." to the input, GRPO with r = I(y_pred = y_GT) - alpha * |L(y_GT) - L(y_pred)|.
- **O1-Pruner:** PPO with Length-Harmonizing Reward, E[L(y_ref)/L(y_pred) - 1] against a reference model, plus accuracy constraints. Marco-o1-7B, QwQ-32B-Preview.
- **Demystifying long CoT (Yeo et al.):** cosine reward over predicted length (different endpoints for correct and wrong answers) plus an exceed-length penalty. They report RL does not consistently increase CoT length or complexity.
- **DAST:** SimPO on length-preference data built around a budget L_budget, a linear combination of the average length of correct responses and the maximum length. No reference model.
- **Kimi k1.5:** length penalty in policy optimization.

### 2. Model-based: SFT on variable-length CoT
Short CoT data is obtained either:
- **after reasoning:** drop the reasoning and distill from question/answer only (Distilling System 2 into System 1); GPT-4 compresses CoT (C3oT); skip low-importance tokens (TokenSkip). Said to give higher reduction rates.
- **during reasoning:** human/random step skipping plus "Solve it in n steps." (LearnSkip); binary search for the optimal token budget (Token-Budget); best-of-N keeping the shortest solution (Self-Training, motivated by short solutions being more frequent than the typical length suggests); weight mixing alpha*dTheta_N + (1-alpha)*dTheta_L of no-reasoning and long-reasoning LoRAs (CoT-Valve). Said to match the model's own knowledge better.

Fine-tuning is standard (LoRA, under 1% of parameters; or full) or progressive (shrink length gradually). Model merging (task vectors, SVD, activation-informed) is another route.

### 3. Output-based: latent reasoning
Coconut (reuse final hidden states as next input embeddings), CODI (self-distillation), CCoT (predict key hidden states as "contemplation tokens"), SoftCoT (frozen LLM plus small soft-token generator), Token Assorted (mix VQ-VAE latent tokens with text), Heima (multimodal), looped transformers.

### 4. Output-based: dynamic reasoning at inference
- **Reward-guided:** Speculative Rejection (large best-of-N batch, periodically drop low-reward partials); Reward-Guided Speculative Decoding (small model drafts steps, a process reward model accepts them, low-scoring ones are redone by the large model).
- **Confidence:** Dynasor/Certaindex (semantic entropy and/or reward scores decide early exit and compute allocation); Dynasor-CoT probing exit; DPTS (parallel tree search, incremental KV cache); Length-filtered Vote (accuracy rises then falls with CoT length; vote within the length group with most reliable predictions); confidence-weighted self-consistency (CISC); self-calibrated early stopping.
- **Consistency:** ST-BoN truncates samples early by latent-embedding consistency, without a reward model.
- **Summarization:** LightThinker (gist tokens, sparse attention); InftyThink (think, summarize, discard history).

### 5. Input-based: prompts
TALE-EP (model estimates its own token budget, then "use less than <Token-Budget> tokens"); Chain-of-Draft (at most 5 words per step); CCoT ("Be concise."); token-complexity study (word, char, token and step limits, symbol-only, Chinese CoT, etc.), which finds all prompt compression strategies lie on one accuracy-length curve per task and remain far below information-theoretic limits.

### 6. Input-based: routing
Claude 3.7 Sonnet (hybrid, criterion undisclosed); RouteLLM (router trained on Chatbot Arena preferences); Sketch-of-Thought (DistilBERT router picks one of three concise styles); Self-REF (fine-tuned confidence tokens trigger escalation); "Confident or Seek Stronger" (uncertainty-based on-device routing).

## Data, small models, evaluation
- **Data efficiency:** LIMO uses 817 samples and beats models trained on over 100,000; s1 uses 1,000 traces plus "budget forcing" and s1-32B exceeds o1-preview on MATH and AIME24; S2R needs 3,100 initialization samples.
- **Small models:** "Small Model Learnability Gap" (distilling long CoT from large models is hard; mix long and short). Quantization preserves reasoning remarkably well, whereas pruning severely degrades it; small models still struggle with instruction following. Another benchmark: parameter count affects knowledge retention more than reasoning, and shorter outputs generally go with better performance.
- **Evaluation:** Sys2Bench (11 datasets; no inference-time technique wins everywhere); with suitable test-time scaling a 1B model can beat a 405B model on MATH-500; agentic overthinking study (4,018 trajectories): choosing low-overthinking-score solutions improves performance 30% and cuts compute 43%; missing-premise questions trigger long repetitive thinking; S1-Bench tests simple tasks.

## Experimental setup, results, ablations
None of its own: no common benchmark, hardware, or head-to-head numbers. Tables compare methods qualitatively (data, models, optimizer, training-free or not). Numbers above are second-hand claims from cited papers, without their conditions.

## Negative or conflicting findings reported
- Longer CoT is not monotonically better (Length-filtered Vote; overthinking studies), while another cited study finds longer reasoning tends to help.
- Pruning harms reasoning.
- Safety versus efficiency: less self-checking may weaken defenses; longer outputs help self-correction but some attacks exploit them; slowdown (prompt injection) attacks inflate reasoning.
- RL versus SFT: no clear winner; the authors suggest combining them.

## Limitations
**Stated by the authors:** the field is at an early stage; RL can be unpredictable and costly; SFT may fail outside its training data.

**Noticed by me (reader's critique):**
- No quantitative comparison: token reduction versus accuracy loss is never tabulated, so methods cannot be ranked.
- "Efficiency" is mostly equated with output length. Overhead of routers, reward models, best-of-N, probes and latent modules (wall-clock, energy, memory, batching effects) is not analyzed.
- Interaction with the serving stack (speculative decoding, prefix/KV caching, batching, quantization) is barely treated; no study of combining methods.
- Many works get one line or only a taxonomy entry. Coverage ends around mid-2025.
- "First structured survey" is self-declared. Section 3.1 points to "Table 5" for length rewards, but they are in Table 1.

## Open questions and hooks for a new paper (my suggestions, not from the paper)
- **Common benchmark:** same models and hardware, measuring accuracy, tokens, latency, energy and dollars per correct answer for prompt limits, fine-tuned concise models, early exit and routing, alone and stacked. Are the savings additive?
- **Semantic caching:** cache reasoning traces, summaries or per-question token budgets; a similar past query could set the budget (TALE-EP without the extra call) or the route.
- **Speculative decoding:** step-level draft/target delegation (RSD) combined with certainty-based exit; does concise-style fine-tuning change draft acceptance rates?
- **KV cache:** summarize-and-discard methods (InftyThink, LightThinker) rewrite context; quantify the loss of prefix reuse against memory saved.
- **Quantization:** quantization reportedly preserves reasoning, but does it change reasoning length, and so erase the per-token speedup? The survey does not say.
- **Cascades/routing:** one policy choosing model, thinking on/off and budget together; compare confidence signals (tokens, semantic entropy, consistency) on equal cost.
- **Reasoning budgets:** budget estimation error and its accounting; prompt-based length control versus trained control under hard limits.
- **Theory:** the gap between prompt compression and the token-complexity limit is unexplained.
- **Robustness:** do concise-trained or budgeted systems resist slowdown attacks and missing-premise inputs?
