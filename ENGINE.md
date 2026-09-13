# ENGINE — models, hardware, and speed

Jarvis is model-agnostic. There is **no single "the engine"**: different
tasks need different-sized models, and the `core/model_router.py` picks
one per role. Swap any of them in `config.py` — no code changes.

## The five roles

| Role | Job | What matters | Good default (small/fast) | Step up |
|---|---|---|---|---|
| `chat` | conversation + RAG answers | capability | `llama3.2` (3B) | 7–14B uncensored (below) |
| `intent` | command classification | **speed** | `llama3.2` (3B) or smaller | — keep it tiny |
| `code` | self-coding loop | code quality | `llama3.2` | `qwen2.5-coder:7b` |
| `embed` | semantic memory | small + fast | `nomic-embed-text` | — |
| `vision` | screen OCR fallback | small multimodal | `llava` (7B) | `moondream` (1.8B, faster) |

The fast rule-based parser (`core/intent_parser.py`) still handles the
common commands first, so the `intent` model only runs on the stragglers
— that's already the biggest latency win.

## Hardware tiers (GGUF, Q4_K_M unless noted)

Approximate VRAM needs (quantization file size ≈ what must fit on GPU
for full speed):

| Your hardware | Chat model (uncensored options in the next section) | Notes |
|---|---|---|
| CPU only, 8 GB RAM | `llama3.2:3b` / `qwen2.5:3b` | ~5–10 tok/s, usable for chat |
| CPU only, 16 GB+ RAM | `qwen2.5:7b` Q4 | ~4–6 tok/s, slow but works |
| 4 GB VRAM | 3–4B Q4 | fast |
| 6–8 GB VRAM | 7–8B Q4/Q5 (`qwen2.5:7b`, `llama3.1:8b`) | the sweet spot |
| 12 GB VRAM | 12–14B Q4 (`mistral-nemo:12b`, `qwen2.5:14b`) | strong |
| 16 GB VRAM | 14B Q5/Q8 | strong + higher quality |
| 24 GB VRAM | 32B Q4 (`qwen2.5:32b`) | very strong |
| 48 GB VRAM | 70B Q4 | overkill for a desktop assistant |

Rule of thumb: **fit the whole model in VRAM, or you pay in speed.** A
partially-offloaded 14B is usually slower than a fully-resident 8B.

## This machine (pinned)

> **20 GB RAM · 6 GB VRAM · 1 TB Samsung 980 NVMe.** Recorded in the repo
> so recommendations stay matched to the actual hardware, not a guess.

The 6 GB VRAM slot caps what runs fully on-GPU, but **20 GB RAM + a fast
NVMe changes the calculus**: you can run a **MoE (mixture-of-experts)
model with partial offload** and still get usable speed, because only the
active experts (~3B params/token) are touched per token.

**Recommended — chat/code (strongest fit):**
`Qwen3-30B-A3B` **abliterated** — a 30B MoE with ~3B active per token.
At `IQ2`/`IQ3` GGUF quants it's ~8–14 GB on disk and runs on this box
with offload, yet reasons far above any dense 7–8B:

```bash
# huihui-ai build (well-regarded abliteration):
#   https://huggingface.co/huihui-ai/Huihui-Qwen3-30B-A3B-abliterated
# community-favoured alternative (lowest hallucination of the 4 tested):
#   https://huggingface.co/mradermacher/Qwen3-30B-A3B-abliterated-erotic-i1-GGUF
ollama create qwen3-30b-a3b-abliterated -f Modelfile   # FROM ./...IQ3_M.gguf
```

**Comfortable fallback (speed):** `Qwen3-8B` abliterated
(Josiefied-Qwen3-8B-abliterated) or Dolphin-Phi 2.7B for near-instant
replies. Fully fits in VRAM.

**Newer but heavier (needs the NVMe + RAM, borderline):** GLM-4.7-Flash
Heretic (30B MoE / 3B active, ~14 GB Q4) and Qwen3.6-35B-A3B (~14 GB
Q2_K_P) exceed 6 GB VRAM and only work with aggressive CPU/RAM offload —
slower, but the strongest. Try them if the 30B-A3B feels thin.

**Optional "deep think" tier:** [Colibri](https://github.com/JustVugg/colibri)
is a pure-C MoE-only server that streams experts straight from NVMe — it
can run huge models (e.g. GLM-5.2 744B) in ~25 GB RAM. Cold-generation is
~0.05–0.1 tok/s, so treat it as an occasional deep-thought channel
(`coli serve` exposes an OpenAI-compatible endpoint; point a role at it
via `base_url`), not the everyday model.

**Rest of the roles:** `intent` = tiny (Qwen3-4B / llama3.2), `embed` =
`nomic-embed-text`, `vision` = `moondream` (faster than llava).

## Uncensored models (local, free)

"Uncensored" in the local-LLM world means the refusal direction has been
removed (abliteration) or never strongly trained (Dolphin). All of these
run fully offline via Ollama:

- **Abliterated Qwen/Llama** (huihui-ai / failspy) — best all-rounders.
  `Qwen2.5-7B-Instruct-abliterated`, `Llama-3.1-8B-Instruct-abliterated`,
  `Llama-3.2-3B-Instruct-abliterated`. Keep most capability, drop refusals.
- **Dolphin 3.0** (cognitivecomputations) — purpose-built uncensored.
  `dolphin3` (8B), `dolphin-mistral` (7B), and Qwen/Mistral-Nemo variants.
  Several are in Ollama's library directly: `ollama pull dolphin3`.
- **Wizard-Vicuna-Uncensored / llama2-uncensored** — older, smaller; fine
  on very limited hardware (`ollama pull wizard-vicuna-uncensored`).

### Importing an abliterated model (GGUF) into Ollama

```bash
# 1. Download the GGUF from Hugging Face, e.g.
#    https://huggingface.co/huihui-ai/Qwen2.5-7B-Instruct-abliterated
#    -> ...Q4_K_M.gguf

# 2. Create a Modelfile next to it:
#    FROM ./qwen2.5-7b-instruct-abliterated-Q4_K_M.gguf
#    PARAMETER temperature 0.7
#    PARAMETER num_ctx 4096

# 3. Register it and point config.CHAT_MODEL at it:
ollama create qwen2.5-abliterated -f Modelfile
#    then in config.py:  CHAT_MODEL = "qwen2.5-abliterated"
```

### Honest note on "uncensored"

It removes *refusals*, not *limitations*:

- It does **not** make the model smarter — abliteration can slightly
  *reduce* instruction-following and reasoning on some tasks.
- With the model no longer saying "no", the assistant's judgment is
  entirely yours. The real protections are now the ones already built:
  the **audit log**, **face-gating** of powerful actions, the **skill
  origin policy** (LLM-written code gets no shell/network), and the
  **trial + auto-rollback** pipeline. Those matter *more* with an
  uncensored model, not less.
- Check your local laws and any service ToS you point it at.

## Speed tuning (biggest wins first)

1. **Quantize.** `Q4_K_M` is the sweet spot; `IQ4_XS` if VRAM is tight;
   `Q8_0` if you have room.
2. **Route hard commands away from the LLM.** Already done — the rule
   parser answers "open notepad" with no model call at all.
3. **Keep it resident.** `OLLAMA_KEEP_ALIVE = "30m"` (already wired) —
   avoids a model reload on every turn. Tune up/down to your RAM.
4. **Shrink context.** `MODEL_OPTIONS["num_ctx"] = 4096` (already wired).
   Context is RAM and time; `CHAT_HISTORY_CONTEXT` already caps history
   at 20 messages.
5. **KV cache quantization** (long context only):
   `OLLAMA_KV_CACHE_TYPE=q8_0` (or `q4_0`).
6. **Flash attention** (modern NVIDIA): `OLLAMA_FLASH_ATTENTION=1`.
7. **Streaming replies** (not yet implemented) — cut *perceived* latency
   by speaking sentence-by-sentence as the model generates.
8. **Backends with more knobs**: llama.cpp server, or TabbyAPI/exllamav2
   (NVIDIA) and vLLM (throughput). The router only needs an Ollama-HTTP
   endpoint, so a backend swap is a `OLLAMA_HOST` change.

## Recommended starting config

```python
# THIS machine (20 GB RAM / 6 GB VRAM / 1 TB NVMe) -- see pinned section:
CHAT_MODEL   = "qwen3-30b-a3b-abliterated"   # 30B MoE, ~3B active, IQ3 GGUF
CODE_MODEL   = "qwen3-30b-a3b-abliterated"   # same MoE; or qwen2.5-coder:7b
INTENT_MODEL = "qwen3:4b"                    # tiny + fast
EMBED_MODEL  = "nomic-embed-text"
VISION_MODEL = "moondream"                   # 1.8B, faster than llava

# Speed fallback (fully VRAM-resident):
#   CHAT_MODEL = "josiefied-qwen3-8b-abliterated"
```

If you're CPU-only, drop `CHAT_MODEL` to a 3B abliterated build and keep
`INTENT_MODEL` even smaller. If you have 12 GB+ VRAM, move chat to a 14B
abliterated Qwen and code to `qwen2.5-coder:14b`.
