# LLM Inference on a Laptop — A Hands-On Guide

> Can a regular laptop with 8 GB VRAM run a 30B-parameter language model? Yes — and at near-chat speed. This repo shows exactly how, with measured numbers and reproducible commands.

A practical, beginner-friendly walkthrough of running modern open-weight LLMs on a single laptop, written for AI enthusiasts who want to *understand* what they're doing — not just paste commands. Every concept is explained with kitchen analogies, every flag has a one-line "why," and every speed number was measured on real hardware.

---

## Who this is for

- **Tinkerers** who just bought a gaming laptop and want to run their own ChatGPT.
- **AI engineers** sizing up local-inference setups before committing to a cloud bill.
- **Students** learning how transformers actually run on hardware (VRAM, KV cache, MoE, quantization).
- **Anyone** who's seen "70B" on a leaderboard and wondered if they could fit it on their machine.

If you're any of these, you'll get more out of this repo than yet another `ollama run` blog post.

---

## What's inside

```mermaid
flowchart TD
    START[/"You arrived here"/]:::start
    START --> Q1{"New to local LLMs?"}
    Q1 -->|Yes — read first| L["📘 LESSONS_LEARNED.md<br/>Theory: VRAM, MoE, quantization,<br/>KV cache, 2026 landscape"]:::theory
    Q1 -->|"No, ready to run"| H["🛠️ HOW_TO_RUN.md<br/>Commands, flags, recipes,<br/>tuning walkthroughs"]:::howto
    L --> H
    H --> B["📊 BENCHMARKS.md<br/>Real measured tok/s<br/>per model on this hardware"]:::bench
    H --> S["⚡ run_bench.sh<br/>One-liner benchmark wrapper"]:::script
    classDef start fill:#dbeafe,stroke:#2563eb,color:#000
    classDef theory fill:#dcfce7,stroke:#16a34a,color:#000
    classDef howto fill:#fde68a,stroke:#ca8a04,color:#000
    classDef bench fill:#e0e7ff,stroke:#4f46e5,color:#000
    classDef script fill:#fef3c7,stroke:#ca8a04,color:#000
```

| File | What it covers | Read when… |
|---|---|---|
| **[LESSONS_LEARNED.md](LESSONS_LEARNED.md)** | The theory tutorial — written in the spirit of the Feynman technique. Kitchen analogies for VRAM/RAM/disk, why MoE changes the game, how quantization works, what the KV cache is, the 2026 model landscape. | Start here if you're new. |
| **[HOW_TO_RUN.md](HOW_TO_RUN.md)** | The hands-on companion — every command, every flag, every error you might hit. Quick-start chat, benchmark recipes, MoE tuning walkthrough, server mode, Ollama path, troubleshooting. | When you want to actually run something. |
| **[BENCHMARKS.md](BENCHMARKS.md)** | Measured speed results on the test machine. Updated as new models are tested. | When deciding which model to download for *your* machine. |
| **[HARDWARE_BEYOND_CUDA.md](HARDWARE_BEYOND_CUDA.md)** | Waking up the *other* accelerators on this laptop — Radeon 880M iGPU via Vulkan, XDNA NPU via XRT / onnxruntime-vitisai, ROCm. What's installed at the kernel level, what's missing in userspace, install commands, and per-accelerator workload fit. | When you want to use the iGPU or NPU concurrently with the RTX 5060. |
| **[SERVING_AT_SCALE.md](SERVING_AT_SCALE.md)** | **Why serving an LLM is an operating-systems problem.** The KV-cache memory wall (one H100 holds ~29 conversations), PagedAttention as virtual memory, continuous batching as preemptive scheduling, prefill/decode disaggregation — plus a claims audit correcting a viral version of this story. Ships `kv_cache_calc.py`. | When you wonder how ChatGPT-scale actually works. |
| **[LOCAL_CLUSTER.md](LOCAL_CLUSTER.md)** | **Buyer's guide to a local LLM cluster** — recommendations first, then the reasoning. Whether you need a cluster at all, the three numbers that decide it (capacity / bandwidth / latency), sparse vs dense, pipeline vs tensor splitting, every option priced (used 3090s, Threadripper builds, Mac Studio, Mac mini clusters, DGX Spark, Strix Halo), the traps, and running costs. | Before you spend money on hardware. |
| **[DIFFUSIONGEMMA.md](DIFFUSIONGEMMA.md)** | **Jev vs DiffusionGemma vs Qwen: fast AI decisions, measured.** Speed, tokens, cost, and accuracy for TypeSafe's Jev (cloud) and two local models. **DiffusionGemma as a Jev-style decision engine on 8 GB.** What TypeSafe's Jev and the open OpenJev are, how a "System One read" gets calibrated answers out of one bidirectional pass, a llama.cpp backend so it runs with expert offload (`diffusiongemma/`), a 400-question benchmark against Qwen 3 30B-A3B, and a claims audit of the viral post. | When you need an LLM to *decide* (classify, route, score) rather than write. |
| **[run_bench.sh](run_bench.sh)** | One-line benchmark wrapper around `llama-bench`. | When iterating on `-ngl` / `-ncmoe` settings. |
| **[HARDWARE_BEYOND_CUDA.md](HARDWARE_BEYOND_CUDA.md)** | The other accelerators on this laptop: AMD Radeon 890M iGPU (Vulkan), XDNA 2 NPU (FastFlowLM / Ryzen AI), and why ROCm doesn't apply here. Real measured numbers showing the iGPU is 1.5–4× slower than CUDA — but useful for concurrent / battery-light workloads. | When you're wondering "is my AMD silicon idle?" or "can I use the NPU?" |
| **[NPU.md](NPU.md)** | Deep dive on the XDNA 2 NPU: install steps (one `.deb` + memlock tweak, no reboot), measured benchmarks (Qwen 3 0.6 B at 92.6 tok/s @ +10 W, 8 B at 11 tok/s — dGPU completely idle the whole time), embeddings (5/sec), and the use cases where it pulls its weight (RAG, voice, parallel-helper LLMs). | When you want to actually use the NPU, not just know it exists. |

---

## The test machine

| Component | Spec |
|---|---|
| GPU | NVIDIA RTX 5060 Laptop, 8 GB VRAM, **Blackwell (sm_120)** |
| CPU | AMD Ryzen AI 9 365 (10C/20T) + Radeon 880M iGPU |
| RAM | 29 GB |
| OS | Ubuntu 26.04 (Resolute) |
| Software | CUDA 13.1, llama.cpp built from source, Ollama 0.21+ |

**Why it's interesting**: 8 GB is *small* for modern LLMs. A 30B dense model at 4-bit takes ~17 GB on its own — more than 2× the GPU. Running anything past ~8B "obviously" needs CPU offload, which is "obviously" slow… until you bring MoE models and modern offload tricks into the picture.

---

## TL;DR results

> Full table in [BENCHMARKS.md](BENCHMARKS.md). Updated as more models are added.

| Model | Size on disk | tok/s (generation) | Verdict |
|---|---:|---:|---|
| Qwen 3 8B (Q4) | 4.7 GB | **63.7** | Daily-fast baseline. Snappy chat. |
| **Qwen 3 30B-A3B MoE** (Q4) | 18 GB | **53.8** | A 30B model at 8B speeds — the headline result. |
| Qwen3.6-35B-A3B MoE (Q4) | 22 GB | **37.8** | Newer 35B MoE with hybrid attn — chat-speed, but ~30 % slower than 30B-A3B. |
| Gemma 4 26B-A4B MoE (Q4) | 17 GB | **28.7** | Smaller MoE, but 262K vocab + 4B active cap offload — only 2 expert layers fit GPU. |
| **Laya** (421M ModernBERT decision classifier) | 0.84 GB | **10 ms / decision** | Open "Jev alternative": 10–60 ms per request, 92 % on sentiment asked as a choice (46 % as yes/no), random-level at Tetris. Very fast, narrow. |
| **Ternary Bonsai 2 27B** (1.75-bit ternary) | **5.9 GB** | **31.7** | A dense 27B entirely on an 8 GB GPU. The best local decision-maker tested: 92.5 % / 86.5 % vs Qwen 30B's 83 % / 65.5 %. |
| **Inkling 2 Mini Uncensored** (26B-A3.4B *looped* MoE, vision, Q4) | 16.5 GB | **36.4** | Its middle 12 layers run 3× per token, so keep *those* experts on the GPU (one `-ot` regex): +21 % over stock `-ncmoe` (30.1). DSpark speculative decoding is slower here. [Details](BENCHMARKS.md#inkling-2-mini--a-looped-moe-choose-which-experts-stay-on-the-gpu). |
| Phi-4-reasoning 14B (Q4) | 8.5 GB | 23.8 | Smartest dense at usable speed. |
| Qwen3.6-27B dense (Q3) | 13 GB | 7.8 | The dense penalty: 7× slower than the 30B MoE. |
| Qwen 3 8B + **TurboQuant turbo2** | 4.7 GB | **28.5 @ 32K** | **Long context unlocked** — FP16 OOMs at 32K. |
| **DiffusionGemma 26B-A4B** as a decision engine (Q4) | 17 GB | **534 ms / decision** | Jev-style reads: 89 % SST-2 / 77 % AG News, 0 output tokens, 20 answers in 363 ms. The real Jev (cloud): 94 % / 85 %, flat 0.34 s, $0.014 per 1,000 decisions. Text generation only 14.6 tok/s. |
| Qwen 3 0.6B on **AMD XDNA 2 NPU** | 0.4 GB | **92.6** | Tiny + chat-fast + ~10 W. dGPU stays free. |
| Qwen 3 8B on **AMD XDNA 2 NPU** | 2.5 GB | 10.9 | Same model, 6× slower than CUDA — but the NPU draws ~10 W vs dGPU's ~50–80 W. |

**Four punchlines in one machine:**

1. **MoE wins on tiny VRAM.** A 30-billion-parameter MoE model runs at near-chat speed on an 8 GB laptop GPU. The trick is `-ncmoe` (CPU-offloaded expert sets) — explained in [HOW_TO_RUN.md §5](HOW_TO_RUN.md).

2. **MoE generation is not free, even at constant active-param count.** The newer **Qwen3.6-35B-A3B** has the same 3 B active params as Qwen 3 30B-A3B, yet runs ~30 % slower on the same hardware (37.8 vs 53.8 t/s). Total weights, expert count (256 vs 128) and hybrid linear/full attention all bend the memory-bandwidth curve — see [BENCHMARKS.md](BENCHMARKS.md) for the full sweep.

3. **TurboQuant unlocks long context.** Stock llama.cpp can't even load Qwen 3 8B at 32K context on this laptop (FP16 KV cache busts VRAM). With [Madreag's TurboQuant fork](https://github.com/Madreag/turbo3-cuda) and `-ctk turbo2 -ctv turbo2` the same model runs at 28.5 tok/s with a 32K-token window — and the 7.5× KV compression is actually *faster* than the 5× variant at long context. Details in [BENCHMARKS.md](BENCHMARKS.md) and [HOW_TO_RUN.md §7.5](HOW_TO_RUN.md).

4. **The XDNA 2 NPU is real, on Linux, and runs alongside the dGPU.** Installed FastFlowLM (one `.deb`, no reboot) and got **92.6 tok/s on Qwen 3 0.6 B at ~+10 W incremental package power** — while `nvidia-smi` confirmed the RTX 5060 sitting idle. Right tool for embeddings, voice, and small parallel helper LLMs while CUDA does the heavy lifting. Install + measurements in [NPU.md](NPU.md).

---

## Quick start (5 minutes)

If you have a similar laptop and want to reproduce this, here's the shortest path:

```bash
# 1. Confirm CUDA toolkit is installed
nvcc --version

# 2. Build llama.cpp with Blackwell support
git clone --depth=1 https://github.com/ggml-org/llama.cpp.git
cd llama.cpp
cmake -B build-cuda \
    -DGGML_CUDA=ON \
    -DCMAKE_CUDA_ARCHITECTURES=120 \
    -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/gcc-13 \
    -DCMAKE_BUILD_TYPE=Release \
    -DLLAMA_CURL=ON
cmake --build build-cuda --config Release -j $(nproc)

# 3. Download a small model
pip install --user "huggingface_hub[cli]"
hf download unsloth/Qwen3-8B-GGUF --include "*Q4_K_M*" --local-dir qwen3-8b

# 4. Chat with it
cd build-cuda/bin
LD_LIBRARY_PATH=. ./llama-cli \
    -m ../../../qwen3-8b/Qwen3-8B-Q4_K_M.gguf \
    -ngl 99 -c 8192
```

Substitute different hardware? Most of this still works — only `CMAKE_CUDA_ARCHITECTURES` changes (look up your GPU's compute capability). Full reasoning in [HOW_TO_RUN.md](HOW_TO_RUN.md).

---

## What you'll learn (theory)

By reading [LESSONS_LEARNED.md](LESSONS_LEARNED.md) you should be able to answer:

1. *Why does my 8 GB GPU let me run a 30B model but struggle with a 14B model?* (MoE vs dense.)
2. *What's the difference between "biggest fast model" and "biggest possible model"?* (VRAM-bound vs RAM-bound.)
3. *Why do most pre-built LLM tools run slowly on a brand-new GPU?* (sm_120 kernels not compiled.)
4. *What's quantization, and why is Q4_K_M the universal default?*
5. *What is the KV cache and why does it explode at long contexts?*
6. *When does TurboQuant help me, and when is it irrelevant?*
7. *When llama.cpp "offloads to CPU," is my AMD CPU actually computing — or just holding RAM?* (Yes, computing. And the iGPU/NPU/ROCm story.)
8. *If I had 2 × RTX 4090, or a Strix Halo with 256 GB unified memory — what changes?* (Walls vs slopes.)
9. *Is a dual-socket motherboard the CPU equivalent of two GPUs?* (No — bandwidth, not cores, is the bottleneck.)

If those don't yet feel obvious, that doc is for you.

---

## What you'll learn (practical)

By following [HOW_TO_RUN.md](HOW_TO_RUN.md) you'll be able to:

- Build llama.cpp from source for any GPU architecture
- Pick the right quantization for your VRAM budget
- Tune `-ngl` and `-ncmoe` to push a model bigger than your GPU
- Stand up an OpenAI-compatible local API server
- Diagnose the most common errors (load failures, gibberish output, CPU fallback)

---

## How this repo will grow

Planned:

- More models in [BENCHMARKS.md](BENCHMARKS.md): GLM-4.6-9B, the Qwen3.6 hybrid-attn family at long context. *(Gemma 4 26B-A4B — done, 28.7 tok/s.)*
- A trophy run with DeepSeek V4 Flash 284B/13B (mmap from disk — yes, on a laptop).
- Long-context numbers for Qwen3.6-35B-A3B with TurboQuant (262 K native, extensible to 1 M — KV compression should make a real-world long-context test fit).
- Comparison column for Ollama vs raw llama.cpp on the same models.
- Notes on `--n-gpu-layers` heuristics for unfamiliar models.

If you reproduce this on different hardware, **PRs adding your numbers to BENCHMARKS.md are very welcome** — the more datapoints, the more useful the guide.

---

## Philosophy

This repo follows three rules:

1. **Numbers, not vibes.** Every claim about speed has a measurement.
2. **Why before what.** Concepts are introduced before commands. If you don't know why a flag exists, you can't tune it.
3. **The Feynman test.** If a section can't be re-explained to a beginner using only what came before it, it's rewritten.

If you find a section that fails any of these, open an issue.

---

## License & credits

Built on top of:
- [llama.cpp](https://github.com/ggml-org/llama.cpp) — the heavy lifting
- [Ollama](https://ollama.com/) — the friendly wrapper
- [Hugging Face](https://huggingface.co/) — model distribution
- Open-weight models from Alibaba (Qwen), Microsoft (Phi), Google (Gemma), and others — without whose releases none of this would be possible
