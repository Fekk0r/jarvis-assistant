# Research: projects similar to Jarvis Assistant

**Research date:** 2026-09-15  
**Scope:** open-source, local/self-hostable personal assistants, agent runtimes,
memory systems, and security-first agent platforms. Commercial services and
paid API paths were treated as exclusions, not recommendations.

## Executive conclusion

Jarvis is not a clone of one existing project. It is a Windows-first Python
assistant that combines local voice/system control, SQLite layered memory,
RAG, web reach, skills, scheduling, self-evolution, and a full-auto audit
policy. The closest references are complementary:

1. **`cedricziel/assistant`** is the closest architectural/philosophical match:
   local Ollama, portable Agent Skills, MCP, scheduled work, SQLite traces,
   and self-improvement proposals. It is Rust and deliberately minimalist,
   while Jarvis is Python/Windows/device-oriented.
2. **`rezaulhreza/jarvis`** has the closest feature overlap: Ollama, intent
   routing, many tools, RAG, SQLite, semantic history, voice, dynamic skills,
   and multi-agent orchestration. It also includes optional hosted providers,
   so Jarvis should borrow ideas only from its local path.
3. **`HKUDS/nanobot`** is the best small-runtime comparison: Python, WebUI,
   tools, memory, MCP, multi-agent delegation, automations, and chat channels.
   Jarvis already has many of those capabilities but has a stronger
   Windows/device and audit focus.
4. **`nearai/ironclaw`** is the strongest security reference: WASM tool
   isolation, capability boundaries, credential injection at the host edge,
   endpoint allowlists, prompt-injection defenses, encrypted local state, and
   hybrid memory. It is Rust/PostgreSQL-oriented, so port the security ideas,
   not its runtime.
5. **`CaviraOSS/LongMemory`** is the most relevant memory reference: immutable
   provenance, temporal truth, project memory, governed assets, graph recall,
   explainable evidence, SQLite, and MCP. It is a memory engine rather than a
   complete assistant and has optional provider integrations.
6. **`moltis-org/moltis`** and **`openclaw/openclaw`** show how a broad gateway
   can combine channels, voice, memory, MCP, scheduling, skills, and sandboxed
   tools. They are useful architecture references but introduce much larger
   runtime and integration surfaces than Jarvis needs today.

**Recommendation:** keep Jarvis as the primary product. Do not replace it with
another project. Selectively adopt three patterns: trace-backed skill
self-improvement, temporal/provenance-aware memory, and stronger capability
sandboxing for acquired/generated code.

## Comparison matrix

| Project | Main strength | Local path | Memory / tools | Self-improvement or safety | What Jarvis should borrow | Why not replace Jarvis |
|---|---|---|---|---|---|---|
| [Jarvis](https://github.com/Fekk0r/jarvis-assistant) | Windows personal assistant with voice, system actions, web reach, memory, RAG, skills, schedules, and audit trail | Ollama/local HTTP, SQLite, Windows scripts | Plugins, local MCP/reference bridges, layered memory, local vectors, RAG | AST scan, origin policy, trial, rollback, audit, local-only model policy, full-auto notification | Continue consolidating one local policy boundary and one evidence/audit model | It is the product being built; its gaps are integration depth and long-run memory quality |
| [cedricziel/assistant](https://github.com/cedricziel/assistant) | Minimal local self-improving assistant | Ollama; Rust binary | Agent Skills, MCP server, orchestrator/workers, scheduler, web UI | Execution traces in SQLite; `self-analyze` proposes skill improvements for review | Trace-to-proposal loop, portable `SKILL.md`, MCP exposure, worker separation | Rust rewrite; less Windows/device/voice/system-assistant coverage |
| [rezaulhreza/jarvis](https://github.com/rezaulhreza/jarvis) | Closest feature list and product naming | Ollama plus optional cloud providers | 35+ tools, RAG, Chroma, SQLite memory, semantic history, dynamic skills, sub-agents, voice/Web UI | Intent routing, tool timeline, context budgets | Dynamic tool selection, tool timeline UX, context budgeting, document ingestion UX | README includes Chutes, Ollama Cloud, Brave, weather, GitHub, ElevenLabs, and other optional API paths that violate Jarvis's local-only policy |
| [HKUDS/nanobot](https://github.com/HKUDS/nanobot) | Small readable personal-agent runtime | Local models supported; optional hosted providers | Python, WebUI, tools, long-term memory, MCP, multi-agent workflows, cron/heartbeat, chat channels | Sandboxing and tool scoping are active concerns; deployment docs include optional paid cloud paths | Small agent loop, heartbeat/cron shape, multi-agent delegation, WebUI task visibility | Its broad chat/runtime ecosystem is a separate product; a direct merge would duplicate Jarvis's parser/executor/memory stack |
| [nearai/ironclaw](https://github.com/nearai/ironclaw) | Defense-in-depth security | Local encrypted state; Ollama supported among providers | Hybrid full-text/vector memory, MCP, WASM tools, scheduler, channels | WASM sandbox, capability permissions, endpoint allowlists, secret host-boundary injection, leak detection, prompt-injection defense | Capability manifests, external-content quarantine, host-boundary secret handling, resource limits | Rust + PostgreSQL/pgvector + sandbox runtime is too heavy for Jarvis's current 20 GB RAM / 6 GB VRAM Windows target |
| [CaviraOSS/LongMemory](https://github.com/CaviraOSS/LongMemory) | Governed temporal/project memory | SQLite default; local/self-hosted server | Immutable nodes, temporal truth, graph edges, provenance, bounded explainable recall, MCP/SDKs | Governance scopes and evidence traces | Add temporal validity, immutable memory events, explainable recall, project/skill/decision asset types to Jarvis SQLite | Memory subsystem, not a voice/device assistant; its full TypeScript service is unnecessary for the first Windows implementation |
| [moltis-org/moltis](https://github.com/moltis-org/moltis) | Security-focused single-binary assistant server | Local models/provider registry; Rust binary | SQLite + FTS + vectors, voice, channels, MCP, browser, cron, hooks, metrics | Sandboxing, vault, checkpoints, destructive-command guard, circuit breakers | Checkpoint-before-mutation, hook circuit breakers, destructive-action policy, local metrics | Large Rust workspace and container/WASM backends exceed the immediate scope |
| [openclaw/openclaw](https://github.com/openclaw/openclaw) | Broad personal-agent gateway and channel ecosystem | Self-hosted gateway; local or other model providers | Many channels, sessions, memory, skills, device/app surfaces, voice, multi-agent routing | Gateway policy, pairing/allowlists, channel controls, large test/ops surface | Gateway/channel abstraction, per-agent session isolation, skills metadata, operational doctor checks | 94k+ commit-scale ecosystem and many optional integrations; adopting it wholesale would dilute the Windows-local Jarvis design and pull in hosted-provider assumptions |

## Capability-by-capability findings

### 1. Agent loop and orchestration

- Jarvis already has a fast parser, LLM fallback, action executor, scheduler,
  reminders, automation manager, and the new dependency-aware local workflow
  engine.
- `assistant`, `nanobot`, and `moltis` make the agent loop / worker boundary
  more explicit. The useful change is not a framework replacement: record each
  task as a stable run with `plan -> steps -> tool calls -> result -> review`.
- `rezaulhreza/jarvis`'s intent-scored dynamic tool selection is a useful UX
  pattern for reducing prompt/tool overhead. Jarvis can implement this in its
  existing plugin registry without adding LangChain or CrewAI as runtime
  dependencies.

### 2. Memory and knowledge

Jarvis already exceeds most simple local assistants with SQLite facts,
episodes, layered Tencent-style memory, embeddings, RAG, local vectors, and
OpenWolf/project-memory references. The most valuable missing concepts are
from LongMemory:

- immutable memory events rather than overwriting facts;
- separate event time from valid time;
- provenance and confidence on every fact/decision;
- explainable recall showing which evidence entered context;
- governed scopes: user, project, agent, task, skill, and session;
- explicit lifecycle operations: reinforce, supersede, decay, archive, forget.

These can be added natively to Jarvis SQLite. Do **not** add a hosted graph or
vector database just to reproduce the diagram.

### 3. Skills and self-improvement

Jarvis has a stronger autonomous acquisition pipeline than most comparisons:
source provenance, static scan, origin policy, self-review, subprocess trial,
installation, rollback, and audit. `cedricziel/assistant` contributes an
important complementary idea: every execution produces a trace, and the
assistant turns traces into a proposed `SKILL.md` improvement.

For Jarvis, the safe equivalent should be:

```text
execution trace -> repeated failure/success pattern -> local proposal
-> static scan + policy -> automatic trial -> install/rollback -> audit
```

Because the standing Jarvis policy is full-auto/no prompts, proposal approval
must be replaced by policy gates, notification, and rollback—not a permission
prompt.

### 4. Safety

IronClaw and Moltis are the strongest references for the next safety phase.
Jarvis should add capability isolation for generated/web-acquired code:

- run acquired skills in a restricted worker process or Windows Job Object;
- give each skill a declared filesystem/network/shell capability set;
- deny secret/environment inheritance by default;
- allowlist outbound hosts for web skills;
- scan tool output for secret exfiltration before it enters memory;
- checkpoint memory/skill state before mutations;
- preserve a tamper-evident action chain in local JSONL/SQLite.

This is compatible with Jarvis autonomy level 4: no prompt, but deterministic
policy, notification, and rollback.

### 5. Voice and Windows UX

The surveyed assistants generally target a gateway, terminal, browser UI, or
cross-platform server. Jarvis remains differentiated by its Windows-first
tray/orb, face/password lock, local speech stack, window/system actions,
PowerShell doctor/startup scripts, and hardware-specific model policy. None of
the compared projects should replace that surface.

## Projects not selected as the main sibling

- **OpenHands**: strong software-engineering agent, not a personal Windows
  assistant.
- **Khoj**: useful personal knowledge/search reference, but narrower than the
  Jarvis runtime.
- **Agent Zero**: broad computer-use/workspace reference, but its model/provider
  and runtime choices are not a direct fit for the strict local-only policy.
- **Open WebUI**: excellent local model UI, but it is a model chat frontend,
  not Jarvis's system-assistant/control-plane replacement.
- **LangChain/LangGraph/CrewAI/PydanticAI**: useful libraries and patterns,
  but Jarvis already has dependency-light native orchestration and should not
  add framework complexity without a demonstrated gap.

## Research-backed implementation plan

### Priority 1 — adopt without new external services

1. Add trace-backed `SkillProposal` records to the existing SQLite skill
   registry, modeled after `assistant`'s trace/self-analyze loop.
2. Add temporal/provenance fields and explainable evidence to the existing
   layered memory, taking the LongMemory concepts but keeping SQLite and local
   embeddings.
3. Add capability-scoped worker execution for non-user skills, using existing
   scan/trial/rollback rather than adding a new agent framework.
4. Add a tool timeline to the existing structured observability API.

### Priority 2 — evaluate only if a concrete gap remains

- Compare Nanobot's heartbeat/goal scheduling against the existing automation
  manager.
- Compare Moltis checkpoint/hook semantics against Jarvis skill and memory
  mutation paths.
- Benchmark IronClaw-like isolation on Windows before considering a WASM
  runtime.

### Explicit non-goals

- No hosted model, paid API, SaaS memory, cloud observability, or managed
  deployment.
- No replacement of Jarvis with OpenClaw, Nanobot, Rust assistant, or a
  framework stack.
- No automatic cloning/execution of community skills merely because a project
  lists them.
- No downloading model weights during this research.

## Sources

- [OpenClaw](https://github.com/openclaw/openclaw)
- [cedricziel/assistant](https://github.com/cedricziel/assistant)
- [rezaulhreza/jarvis](https://github.com/rezaulhreza/jarvis)
- [HKUDS/nanobot](https://github.com/HKUDS/nanobot)
- [nearai/ironclaw](https://github.com/nearai/ironclaw)
- [moltis-org/moltis](https://github.com/moltis-org/moltis)
- [CaviraOSS/LongMemory](https://github.com/CaviraOSS/LongMemory)
