# Reproducible setup for inferenceoptimizationbench. Only needs curl (+ unzip for LongBench).
HF   := https://huggingface.co/datasets
DS   := datasets
CURL := curl -fL --retry 3 -C - --create-dirs

# <hf org>/<hf repo>/<file path in repo>  -> saved as datasets/<hf org>/<hf repo>/<file path>
DATASETS_SMALL := \
	nyu-mll/glue/qqp/validation-00000-of-00001.parquet \
	openai/gsm8k/main/test-00000-of-00001.parquet \
	HuggingFaceH4/MATH-500/test.jsonl \
	cais/mmlu/all/test-00000-of-00001.parquet \
	cais/mmlu/all/dev-00000-of-00001.parquet \
	TIGER-Lab/MMLU-Pro/data/test-00000-of-00001.parquet \
	hotpotqa/hotpot_qa/distractor/validation-00000-of-00001.parquet \
	abisee/cnn_dailymail/3.0.0/test-00000-of-00001.parquet \
	openai/openai_humaneval/openai_humaneval/test-00000-of-00001.parquet \
	zai-org/LongBench/data.zip

# vCache benchmarks (ship precomputed embeddings + LLM responses), ~13 GB total
DATASETS_LARGE := \
	vCache/SemBenchmarkLmArena/train.parquet \
	vCache/SemBenchmarkClassification/train.parquet \
	vCache/SemBenchmarkSearchQueries/train.parquet

define fetch
	@for f in $(1); do \
		repo=`echo $$f | cut -d/ -f1-2`; path=`echo $$f | cut -d/ -f3-`; \
		echo ">> $$f"; \
		$(CURL) -sS -o $(DS)/$$f $(HF)/$$repo/resolve/main/$$path || exit 1; \
	done
endef

MODELS := \
	unsloth/Qwen3-8B-GGUF/Qwen3-8B-Q8_0.gguf \
	unsloth/Qwen3-8B-GGUF/Qwen3-8B-Q6_K.gguf \
	unsloth/Qwen3-8B-GGUF/Qwen3-8B-Q4_K_M.gguf \
	unsloth/Qwen3-8B-GGUF/Qwen3-8B-Q3_K_M.gguf \
	unsloth/Qwen3-8B-GGUF/Qwen3-8B-Q2_K.gguf \
	unsloth/Qwen3-1.7B-GGUF/Qwen3-1.7B-Q8_0.gguf \
	unsloth/Qwen3-0.6B-GGUF/Qwen3-0.6B-Q8_0.gguf \
	gpustack/bge-m3-GGUF/bge-m3-Q8_0.gguf

.PHONY: models
models: ## download GGUF models (~31 GB) into models/
	@for f in $(MODELS); do \
		repo=`echo $$f | cut -d/ -f1-2`; file=`echo $$f | cut -d/ -f3`; \
		echo ">> $$f"; \
		$(CURL) -sS -o models/$$file https://huggingface.co/$$repo/resolve/main/$$file || exit 1; \
	done

.PHONY: datasets datasets-large datasets-all datasets-check

datasets: ## download small evaluation datasets (~0.3 GB)
	$(call fetch,$(DATASETS_SMALL))
	@cd $(DS)/zai-org/LongBench && unzip -qo data.zip

datasets-large: ## download vCache semantic-cache benchmarks (~13 GB)
	$(call fetch,$(DATASETS_LARGE))

datasets-all: datasets datasets-large

datasets-check: ## list downloaded dataset files
	@find $(DS) -type f \( -name '*.parquet' -o -name '*.jsonl' \) | sort | xargs du -h

# ---------------------------------------------------------------- infrastructure
# Servers: llm :8101 (MODEL, CTX, NP, EXTRA), llm2 :8102 (MODEL2, ...), embed :8103.
#   make up MODEL=Qwen3-8B-Q4_K_M.gguf EXTRA="-ctk q8_0 -ctv q8_0"
SERVICES ?= llm
export UID_GID := $(shell id -u):$(shell id -g)

# Engine. Without ENGINE everything runs on the reference: stock llama.cpp b13793, image tag stock-b13793
# (owner's decision, 2026-12-29). Every number before that day was measured on b12444: add LLAMA=b12444 for
# that engine; its image tags carry no release (latest = stock, and stock, trace, twin, ...).
#   make engine-src                       the source of the release in engine/src, to read and to edit
#   make engine-patch ENGINE=x            save the changes made in engine/src as engine/x.patch
#   make engine-reset                     engine/src back to the release
#   make image ENGINE=x                   build the release with engine/x.patch into the image tag x-b13793
#   make up ENGINE=x NP=12 ...            run it (llm and llm2; embed stays on the stock engine)
#   make image ENGINE=stock               the reference itself, tag stock-b13793 (control arm)
#   make image ENGINE=stock LLAMA=b14000  a newer upstream release, tag stock-b14000 (rival arm)
#   make up LLAMA=b12444 ...              the old reference (image latest); ENGINE=x LLAMA=b12444 is the tag x
# ENGINE and LLAMA are taken from the command line only (make up ENGINE=x LLAMA=y). A value left in the
# environment must not pick the engine: tmux keeps the environment of the make that started its server, and
# on 2026-12-29 a stale LLAMA=b12444 there sent an hour of tests to the old engine.
ifneq ($(origin ENGINE),command line)
ENGINE :=
endif
ifneq ($(origin LLAMA),command line)
LLAMA := b13793
endif
export LLAMA
export ENGINE_PATCH := $(or $(ENGINE),stock)
export ENGINE_TAG   := $(if $(filter b12444,$(LLAMA)),$(or $(ENGINE),latest),$(or $(ENGINE),stock)-$(LLAMA))

.PHONY: image engine-src engine-patch engine-reset up down ready
image: ## build an engine image: make image ENGINE=<patch name>
	@if [ -z "$(ENGINE)" ] && [ -z "$(FORCE)" ]; then echo "name an engine: make image ENGINE=<name> (ENGINE=stock is the reference; FORCE=1 builds without a name)"; exit 1; fi
	@test -f engine/$(ENGINE_PATCH).patch || { echo "engine/$(ENGINE_PATCH).patch not found"; exit 1; }
	docker compose build llm
	@echo "built inferenceoptimizationbench-llama:$(ENGINE_TAG)"

engine-src: ## put the source of the llama.cpp release LLAMA into engine/src (git-ignored); moves an existing clone
	@if [ ! -d engine/src ]; then git clone --depth 1 --branch $(LLAMA) https://github.com/ggml-org/llama.cpp engine/src; \
	elif [ "$$(git -C engine/src describe --tags --exact-match 2>/dev/null)" != "$(LLAMA)" ]; then \
		if [ -n "$$(git -C engine/src status --porcelain)" ]; then echo "engine/src has unsaved changes: make engine-patch ENGINE=<name>, then make engine-reset"; exit 1; fi; \
		git -C engine/src fetch -q --depth 1 origin tag $(LLAMA) && git -C engine/src checkout -q $(LLAMA); fi
	@git -C engine/src describe --tags --always

engine-patch: ## save the changes in engine/src (new files too) as engine/$(ENGINE).patch
	@if [ -z "$(ENGINE)" ] || [ "$(ENGINE)" = stock ]; then echo "name the change: make engine-patch ENGINE=<name> (not stock)"; exit 1; fi
	@git -C engine/src add -A && git -C engine/src diff --cached > engine/$(ENGINE).patch
	@git -C engine/src diff --cached --stat | tail -1

engine-reset: ## throw away the changes in engine/src
	@git -C engine/src reset -q --hard && git -C engine/src clean -qfd && git -C engine/src status --short | wc -l

up: ## start SERVICES and wait until they answer
	@mkdir -p slots
	docker compose up -d --force-recreate $(SERVICES)
	@$(MAKE) --no-print-directory ready

down: ## stop all servers
	docker compose down

ready: ## wait for /health of every running server, then send one real request
	@for s in $(SERVICES); do \
		case $$s in llm) p=8101;; llm2) p=8102;; embed) p=8103;; rerank) p=8104;; esac; \
		printf "waiting for $$s on :$$p "; \
		for i in `seq 300`; do curl -sf localhost:$$p/health >/dev/null && break; printf .; sleep 1; done; \
		curl -sf localhost:$$p/health >/dev/null || { echo " NOT READY"; docker compose logs --tail 20 $$s; exit 1; }; \
		if [ $$s = embed ]; then \
			curl -sf localhost:$$p/v1/embeddings -d '{"input":"ping"}' | grep -q embedding && echo " ok"; \
		elif [ $$s = rerank ]; then \
			curl -sf localhost:$$p/v1/rerank -d '{"query":"ping","documents":["pong"]}' | grep -q results && echo " ok"; \
		else \
			curl -sf localhost:$$p/v1/chat/completions -d '{"messages":[{"role":"user","content":"ping"}],"max_tokens":1}' | grep -q choices && echo " ok"; \
		fi || { echo " REQUEST FAILED"; exit 1; }; \
	done

# ---------------------------------------------------------------- benchmarks
# Each target writes output/<name>/... ; long runs: nohup make bench-<name> > logs/<name>.log 2>&1 &
CACHE_SETS ?= lmarena classification search

.PHONY: build bench-semanticcache bench-vcache
build:
	go build -o bin/ ./cmd/...

bench-semanticcache: build ## static-threshold semantic cache on the vCache benchmarks (no LLM needed)
	@for d in $(CACHE_SETS); do ./bin/semanticcache -dataset $$d || exit 1; done

bench-vcache: build ## vCache policy on the vCache benchmarks (no LLM needed)
	@for d in $(CACHE_SETS); do ./bin/vcache -dataset $$d || exit 1; done

REASONING := gsm8k,math500,mmlu,mmlupro
LONG      := longbench-hotpotqa,longbench-2wikimqa,longbench-musique
REF       := Qwen3-8B-Q8_0.gguf
# Thinking runs: Qwen3 often reasons for several thousand tokens, a 4096 cap truncated up to 40%
# of MATH-500 answers. 12 slots x 21k context, generation cap 16384.
THINK_UP  := NP=12 CTX=262144
THINK_RUN := -workers 12 -max-tokens 16384

.PHONY: bench-baseline-think
bench-baseline-think: build ## only the thinking half of the baseline
	$(MAKE) up MODEL=$(REF) $(THINK_UP)
	./bin/baseline -tag Q8_0 $(THINK_RUN) -think=true -tasks $(REASONING)

.PHONY: bench-baseline
bench-baseline: build ## reference model without any optimization, thinking on and off
	$(MAKE) up MODEL=$(REF) $(THINK_UP)
	./bin/baseline -tag Q8_0 $(THINK_RUN) -think=true -tasks $(REASONING)
	./bin/baseline -tag Q8_0 -workers 12 -think=false -tasks $(REASONING),cnndm
	$(MAKE) up MODEL=$(REF) NP=4 CTX=131072
	./bin/baseline -tag Q8_0-long -workers 4 -n 50 -think=false -tasks $(LONG)

# serverinfo <benchmark> <tag>: store GPU memory of the running server next to the results
define serverinfo
	@mkdir -p output/$(1)/$(2)
	@nvidia-smi --query-compute-apps=process_name,used_memory --format=csv,noheader,nounits | grep /app/llama-server | \
		awk -F', ' '{s=s sep $$2; sep=","} END {print "{\"benchmark\":\"$(1)\",\"tag\":\"$(2)\",\"gpu_memory_mib\":[" s "]}"}' > output/$(1)/$(2)/server.json
	@cat output/$(1)/$(2)/server.json
endef

QUANTS ?= Q6_K Q4_K_M Q3_K_M Q2_K
.PHONY: bench-quantization
bench-quantization: build ## Qwen3-8B at lower GGUF precisions (Q8_0 is the baseline)
	@for q in $(QUANTS); do \
		$(MAKE) --no-print-directory up MODEL=Qwen3-8B-$$q.gguf NP=16 CTX=131072 || exit 1; \
		./bin/quantization -tag $$q -workers 16 -think=false || exit 1; \
		$(MAKE) --no-print-directory up MODEL=Qwen3-8B-$$q.gguf $(THINK_UP) || exit 1; \
		./bin/quantization -tag $$q $(THINK_RUN) -think=true -n 100 -tasks gsm8k,mmlupro || exit 1; \
		$(MAKE) --no-print-directory info NAME=quantization TAG=$$q; \
	done

KVTYPES ?= f16 q8_0 q4_0
.PHONY: bench-kvcachequant
bench-kvcachequant: build ## KV cache stored as f16 / q8_0 / q4_0, long-context tasks
	@for t in $(KVTYPES); do \
		$(MAKE) --no-print-directory up MODEL=$(REF) NP=4 CTX=131072 EXTRA="-ctk $$t -ctv $$t" || exit 1; \
		./bin/kvcachequant -tag $$t -workers 4 -n 50 || exit 1; \
		./bin/kvcachequant -tag $$t -workers 4 -n 100 -tasks gsm8k,mmlu || exit 1; \
		$(MAKE) --no-print-directory info NAME=kvcachequant TAG=$$t; \
	done

.PHONY: info
info:
	$(call serverinfo,$(NAME),$(TAG))

# speculative decoding configurations: <tag>@<server flags, + instead of spaces>
D06 := -md+/models/Qwen3-0.6B-Q8_0.gguf+--spec-type+draft-simple+--spec-draft-n-max
D17 := -md+/models/Qwen3-1.7B-Q8_0.gguf+--spec-type+draft-simple+--spec-draft-n-max
SPEC := none@ draft0.6B-n8@$(D06)+8 draft0.6B-n16@$(D06)+16 draft1.7B-n8@$(D17)+8 draft1.7B-n16@$(D17)+16 ngram-simple@--spec-type+ngram-simple
.PHONY: bench-specdecode
bench-specdecode: build ## draft-model and n-gram speculative decoding, one request at a time
	@for s in $(SPEC); do \
		tag=`echo $$s | cut -d@ -f1`; flags=`echo $$s | cut -d@ -f2 | tr + ' '`; \
		$(MAKE) --no-print-directory up MODEL=$(REF) NP=1 CTX=16384 EXTRA="$$flags" || exit 1; \
		./bin/specdecode -tag $$tag -workers 1 -n 40 -max-tokens 512 -think=false || exit 1; \
		./bin/specdecode -tag $$tag -workers 1 -n 15 -max-tokens 2048 -think=true -tasks gsm8k || exit 1; \
		$(MAKE) --no-print-directory info NAME=specdecode TAG=$$tag; \
	done

.PHONY: bench-prefixcache
bench-prefixcache: build ## prompt prefix reuse in memory and from disk
	$(MAKE) --no-print-directory up MODEL=$(REF) NP=1 CTX=32768
	./bin/prefixcache

.PHONY: bench-thinkingbudget
bench-thinkingbudget: build ## fixed budgets, self-estimated budget, small-model router
	$(MAKE) --no-print-directory up MODEL=$(REF) $(THINK_UP)
	./bin/thinkingbudget $(THINK_RUN)

CHEAP ?= Qwen3-8B-Q3_K_M Qwen3-1.7B-Q8_0
.PHONY: bench-cascade
bench-cascade: build ## cheap model first, strong model (baseline answers) on low confidence
	@for m in $(CHEAP); do \
		$(MAKE) --no-print-directory up SERVICES=llm2 MODEL2=$$m.gguf NP2=16 CTX2=65536 || exit 1; \
		./bin/cascade -tag $$m -workers 16 || exit 1; \
	done

.PHONY: bench-gpu
bench-gpu: bench-prefixcache bench-specdecode bench-kvcachequant bench-cascade bench-thinkingbudget bench-quantization ## all GPU benchmarks after the baseline, in order

.PHONY: bench-tracecompress bench-promptcompress
bench-tracecompress: build ## how much of a reasoning trace must be kept for it to stay useful
	$(MAKE) --no-print-directory up SERVICES="llm llm2" MODEL=$(REF) NP=8 CTX=262144 MODEL2=Qwen3-1.7B-Q8_0.gguf NP2=8 CTX2=262144
	./bin/tracecompress -workers 8 -max-tokens 4096

bench-promptcompress: build ## extractive and small-LLM context compression on long-context QA
	$(MAKE) --no-print-directory up SERVICES="llm llm2 embed" MODEL=$(REF) NP=4 CTX=131072 MODEL2=Qwen3-1.7B-Q8_0.gguf NP2=2 CTX2=65536
	./bin/promptcompress -workers 4 -n 50 -max-tokens 64

.PHONY: bench-cachehint
bench-cachehint: build ## cached neighbour used as an in-context hint and as a speculative draft
	$(MAKE) --no-print-directory up SERVICES="llm embed" MODEL=$(REF) $(THINK_UP)
	./bin/cachehint -tag plain $(THINK_RUN)
	$(MAKE) --no-print-directory up SERVICES="llm embed" MODEL=$(REF) NP=1 CTX=16384
	./bin/cachehint -tag plain-1slot -workers 1 -n 40 -tasks gsm8k -modes nohint-nothink,hint-qa-nothink
	$(MAKE) --no-print-directory up SERVICES="llm embed" MODEL=$(REF) NP=1 CTX=16384 EXTRA="--spec-type ngram-simple --spec-ngram-simple-size-n 4 --spec-ngram-simple-size-m 32"
	./bin/cachehint -tag ngram-1slot -workers 1 -n 40 -tasks gsm8k -modes nohint-nothink,hint-qa-nothink

# ---------------------------------------------------------------- research agent
# The search loop of CLAUDE.md runs unattended inside tmux, so a dropped ssh connection stops neither the
# agent nor its waiters. The stop condition is goal.md (the round limit is set there).
#   make agent                      start a fresh session; it loads its state from the memory files
#   make agent AGENT_MODEL=fable    the same with another model in the main session
#   make agent-attach               open its terminal (detach with Ctrl-b d)
AGENT_MODEL ?= opus
AGENT_FLAGS ?= --remote-control --permission-mode auto
HOURS       ?= 10

.PHONY: agent agent-attach
agent: ## start the research agent in tmux under the goal from goal.md; HOURS=<n> is its time limit
	@if tmux has-session -t agent 2>/dev/null; then echo "tmux session 'agent' exists: make agent-attach (if claude has exited there, type exit first)"; exit 1; fi
	@mkdir -p logs && date -u -d '+$(HOURS) hours' '+%Y-%m-%d %H:%M UTC' > logs/agent-until.txt
	env -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u MAKEOVERRIDES -u LLAMA -u ENGINE -u ENGINE_PATCH -u ENGINE_TAG tmux new-session -d -s agent -c $(CURDIR) 'claude $(AGENT_FLAGS) --model $(AGENT_MODEL) "/goal $$(sed "s/{UNTIL}/$$(cat logs/agent-until.txt)/" goal.md)"; exec bash'
	@echo "started, time limit $$(cat logs/agent-until.txt); open it with: make agent-attach"

agent-attach: ## open the agent's terminal; detach with Ctrl-b d
	tmux attach -t agent
