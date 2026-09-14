# Jarvis Agent Stack — Free and Local Only

This is the implementation of the ten-layer architecture in the supplied
agent-project diagram. The project deliberately does **not** copy or enable
paid SaaS/API providers, hosted vector databases, cloud telemetry, or remote
MCP login.

| Layer | Jarvis implementation | Local/free path |
|---|---|---|
| 1. Strategy & planning | `core/strategy_planner.py` | Atomic JSON strategy: use cases, personas, metrics, constraints |
| 2. Agent design | `core/agent_design.py` | Local roles, task graphs, dependency-checked workflows |
| 3. Model layer | `core/model_router.py`, `core/model_policy.py`, `core/llm_reasoner.py` | Local Ollama/llama.cpp HTTP endpoint; role-based models, bounded options, and guarded output |
| 4. Memory & knowledge | `core/memory.py`, `core/tencent_memory.py`, `core/local_vectors.py`, `core/knowledge.py` | SQLite, local embeddings, pure-Python vectors, local RAG |
| 5. Tools & integrations | `core/plugin_loader.py`, `plugins/`, local MCP bridges | Built-in Windows tools and pinned local source; no paid connectors |
| 6. Orchestration & logic | `core/workflow_engine.py`, `core/automation.py`, `core/reminders.py` | Dependency-aware DAGs, schedules, retries, local callbacks |
| 7. Guardrails & safety | `core/guardrails.py`, `core/skill_manager.py`, face/lock gates | Secret scrubbing, local-only policy, AST scan, trial, rollback, audit |
| 8. Observability & debugging | `core/logging_utils.py`, `core/observability.py`, diagnostics | Rotating audit log, JSONL events, counters and traces on disk |
| 9. Deployment & infrastructure | `install.bat`, `scripts/`, diagnostics, tray | Windows-first local startup and health checks |
| 10. Monitor & improve | `core/feedback_loop.py`, `core/evolution.py` | Local outcome history, suggestions, and gated self-evolution |

## Commands

- `agent architecture`
- `show project strategy`
- `add constraint: no paid APIs`
- `agent ecosystem status`
- `search agent skills for <topic>`
- `openwolf status`
- `search openwolf docs for <topic>`
- `vendor/ARCHITECTURE_SOURCES.md` — 79 pinned source snapshots from the complete checklist

## Explicit non-goals

The logos in the image are not dependencies. Notion, Miro, Airtable, Figma,
Jira, Pinecone, Weaviate, Qdrant, Milvus, Zapier, Make, IFTTT, LangSmith,
Sentry, Datadog, Grafana Cloud, AWS, GCP, Azure, Vercel, OpenAI, Anthropic,
Google-hosted models, and other paid/hosted options are not copied or enabled.
Free/open-source repositories are only used as local source references when
licensed and useful; no API key is added to the repository.
