# Jarvis Assistant — repository source manifest

**Generated:** 2026-09-20
**Purpose:** complete list of repositories requested, injected, vendored, or reviewed for the Jarvis build.

## Summary

- **15** injected/integrated repositories
- **79** pinned architecture-reference repositories
- **3** package-only integrations
- **7** research-only repositories
- Reference repositories are not automatically started or executed.
- Model weights, containers, databases, node_modules, and build output are not included as cloned sources.

## 1. Injected and integrated repositories

| Repository | Source | Local path | Role |
|---|---|---|---|
| [Scrapling](https://github.com/D4Vinci/Scrapling) | https://github.com/D4Vinci/Scrapling | `vendor/Scrapling` | Stealth, dynamic, and basic web fetching |
| [TencentDB-Agent-Memory](https://github.com/TencentCloud/TencentDB-Agent-Memory) | https://github.com/TencentCloud/TencentDB-Agent-Memory | `vendor/TencentDB-Agent-Memory` | Layered local memory reference |
| [Ponytail](https://github.com/DietrichGebert/ponytail) | https://github.com/DietrichGebert/ponytail | `vendor/ponytail` | Minimal-code self-coding discipline |
| [Voicebox](https://github.com/jamiepine/voicebox) | https://github.com/jamiepine/voicebox | `vendor/voicebox` | Local voice/TTS integration reference |
| [OpenWork](https://github.com/modelstudioai/openwork) | https://github.com/modelstudioai/openwork | `vendor/openwork` | Local agent/workspace reference |
| [Firecrawl](https://github.com/firecrawl/firecrawl) | https://github.com/firecrawl/firecrawl | `vendor/firecrawl` | Self-hosted crawling reference |
| [Firecrawl Python SDK](https://github.com/firecrawl/firecrawl-py) | https://github.com/firecrawl/firecrawl-py | `vendor/firecrawl-py` | Python SDK fallback |
| [Agent-Reach](https://github.com/Panniantong/Agent-Reach) | https://github.com/Panniantong/Agent-Reach | `vendor/Agent-Reach` | Web reach/search/read channels |
| [OpenSpace](https://github.com/HKUDS/OpenSpace) | https://github.com/HKUDS/OpenSpace | `vendor/OpenSpace` | Local skill management and optional MCP |
| [OpenWolf](https://github.com/cytostack/openwolf) | https://github.com/cytostack/openwolf | `vendor/openwolf` | Project memory/context governance reference |
| [Reef](https://github.com/diepzee/reef) | https://github.com/diepzee/reef | `vendor/reef` | Shared MCP memory reference |
| [Agency Agents](https://github.com/msitarzewski/agency-agents) | https://github.com/msitarzewski/agency-agents | `vendor/agency-agents` | Specialist agent personas |
| [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp) | https://github.com/DeusData/codebase-memory-mcp | `vendor/codebase-memory-mcp` | Local code knowledge graph MCP |
| [Orca](https://github.com/stablyai/orca) | https://github.com/stablyai/orca | `vendor/orca` | Parallel-agent ADE reference |
| [OpenMontage](https://github.com/calesthio/OpenMontage) | https://github.com/calesthio/OpenMontage | `vendor/OpenMontage` | Agentic video-production reference |

The five ecosystem repositories (Reef, Agency Agents, Codebase Memory MCP, Orca, and OpenMontage) are additionally pinned in `vendor/AGENT_ECOSYSTEM_PROVENANCE.json`. OpenSpace and OpenWolf have their own provenance files.

## 2. Pinned architecture-reference repositories

| Category | Repository | Source | Pinned commit | Local snapshot |
|---|---|---|---|---|
| Strategy & Planning | [joplin](https://github.com/laurent22/joplin) | https://github.com/laurent22/joplin | `de42dc1e48e38c171325d35c1d5cd5d4872b6e92` | `vendor/architecture/joplin` |
| Strategy & Planning | [logseq](https://github.com/logseq/logseq) | https://github.com/logseq/logseq | `be800f171172c259d4dd942346e4d247a0783738` | `vendor/architecture/logseq` |
| Strategy & Planning | [appflowy](https://github.com/AppFlowy-IO/AppFlowy) | https://github.com/AppFlowy-IO/AppFlowy | `5cf3a365dec0d59f64bad1ee4bb1050471a39b93` | `vendor/architecture/appflowy` |
| Strategy & Planning | [affine](https://github.com/toeverything/AFFiNE) | https://github.com/toeverything/AFFiNE | `868acf8505eb349223e367ef75070d24eb04f7ad` | `vendor/architecture/affine` |
| Strategy & Planning | [openproject](https://github.com/opf/openproject) | https://github.com/opf/openproject | `3bb42c94fb56e7bc1ff3eecbfba4cc5bd65ac100` | `vendor/architecture/openproject` |
| Strategy & Planning | [plane](https://github.com/makeplane/plane) | https://github.com/makeplane/plane | `2f895b82dad839c730c36a5c0cbc046f1e5d6b56` | `vendor/architecture/plane` |
| Strategy & Planning | [taiga](https://github.com/taigaio/taiga-back) | https://github.com/taigaio/taiga-back | `eb0803da0150523c990e46a4e47e7447f402b4aa` | `vendor/architecture/taiga` |
| Strategy & Planning | [vikunja](https://github.com/go-vikunja/vikunja) | https://github.com/go-vikunja/vikunja | `930f594614d6e05afafb98e24eba5054bcd6c064` | `vendor/architecture/vikunja` |
| Agent Design | [excalidraw](https://github.com/excalidraw/excalidraw) | https://github.com/excalidraw/excalidraw | `4e758db17e10715aafcdfb98e6741b292631c300` | `vendor/architecture/excalidraw` |
| Agent Design | [diagrams-net](https://github.com/jgraph/drawio) | https://github.com/jgraph/drawio | `f3abfe0f082c18f7b4fee8a34c2d07b1987687fd` | `vendor/architecture/diagrams-net` |
| Agent Design | [mermaid](https://github.com/mermaid-js/mermaid) | https://github.com/mermaid-js/mermaid | `c4251fe57c57ea96d2d902f7d693082ebf3c29d9` | `vendor/architecture/mermaid` |
| Agent Design | [plantuml](https://github.com/plantuml/plantuml) | https://github.com/plantuml/plantuml | `9b790d365224f44bac2679176fe1c636df60ddff` | `vendor/architecture/plantuml` |
| Agent Design | [langchain](https://github.com/langchain-ai/langchain) | https://github.com/langchain-ai/langchain | `41d357287c0470f70e45e232c711013258c0ac1a` | `vendor/architecture/langchain` |
| Agent Design | [langgraph](https://github.com/langchain-ai/langgraph) | https://github.com/langchain-ai/langgraph | `230927fb3a9ac9b2893a30322b4dfea7cdea9a8f` | `vendor/architecture/langgraph` |
| Agent Design | [llama-index](https://github.com/run-llama/llama_index) | https://github.com/run-llama/llama_index | `7169bcd0dca2e16aecc8e0247f34e50079d9c0d5` | `vendor/architecture/llama-index` |
| Agent Design | [crewai](https://github.com/crewAIInc/crewAI) | https://github.com/crewAIInc/crewAI | `66ef97c73e5459059274c5117e48e2e5ba50a871` | `vendor/architecture/crewai` |
| Agent Design | [pydantic-ai](https://github.com/pydantic/pydantic-ai) | https://github.com/pydantic/pydantic-ai | `fbedb5911418a83812cd7de7e45fa23f84f05587` | `vendor/architecture/pydantic-ai` |
| Agent Design | [agent-framework](https://github.com/microsoft/agent-framework) | https://github.com/microsoft/agent-framework | `0ff9e40cd41d5aae9514b76c20f86614a739a9e7` | `vendor/architecture/agent-framework` |
| Model Layer | [llama-cpp](https://github.com/ggml-org/llama.cpp) | https://github.com/ggml-org/llama.cpp | `1bc7a5af0d14b1fb72f266abbd1237b394187115` | `vendor/architecture/llama-cpp` |
| Model Layer | [ollama](https://github.com/ollama/ollama) | https://github.com/ollama/ollama | `891b0862320cf3a4d06730d03aaec10521596217` | `vendor/architecture/ollama` |
| Model Layer | [vllm](https://github.com/vllm-project/vllm) | https://github.com/vllm-project/vllm | `ba2ae9f23961ac67bc5c055da8c26fbd660989c6` | `vendor/architecture/vllm` |
| Model Layer | [open-webui](https://github.com/open-webui/open-webui) | https://github.com/open-webui/open-webui | `0a7c15832fb30b1903753e83f81dc7d27e5b0944` | `vendor/architecture/open-webui` |
| Model Layer | [qwen](https://github.com/QwenLM/Qwen3) | https://github.com/QwenLM/Qwen3 | `7a2f61ffc7a20d47efcd2bf97f6f2bf52729042e` | `vendor/architecture/qwen` |
| Model Layer | [llama-models](https://github.com/meta-llama/llama-models) | https://github.com/meta-llama/llama-models | `0e0b8c519242d5833d8c11bffc1232b77ad7f301` | `vendor/architecture/llama-models` |
| Model Layer | [mistral](https://github.com/mistralai/cookbook) | https://github.com/mistralai/cookbook | `16e1ddd1f2c91576ebd65ca05ddd3f08f8a0ec48` | `vendor/architecture/mistral` |
| Model Layer | [gemma](https://github.com/google/gemma_pytorch) | https://github.com/google/gemma_pytorch | `014acb7ac4563a5f77c76d7ff98f31b568c16508` | `vendor/architecture/gemma` |
| Model Layer | [phi](https://github.com/microsoft/Phi-3CookBook) | https://github.com/microsoft/Phi-3CookBook | `e0e42866aefd65565769f23e7df008696f610e0d` | `vendor/architecture/phi` |
| Memory & Knowledge | [qdrant](https://github.com/qdrant/qdrant) | https://github.com/qdrant/qdrant | `6ab21cac18ebb6f4ae29102c7f8f5cc11affd5de` | `vendor/architecture/qdrant` |
| Memory & Knowledge | [weaviate](https://github.com/weaviate/weaviate) | https://github.com/weaviate/weaviate | `a7af84b6a508cc63bd25e3517103292ca3100ce2` | `vendor/architecture/weaviate` |
| Memory & Knowledge | [milvus](https://github.com/milvus-io/milvus) | https://github.com/milvus-io/milvus | `a7941e8b6ff5b9de4cdc7b365b03243b59ed9cd0` | `vendor/architecture/milvus` |
| Memory & Knowledge | [pgvector](https://github.com/pgvector/pgvector) | https://github.com/pgvector/pgvector | `efa08fda9ec485d80292d0487a77939c087dedcc` | `vendor/architecture/pgvector` |
| Memory & Knowledge | [chroma](https://github.com/chroma-core/chroma) | https://github.com/chroma-core/chroma | `da60f6821a050757f30d9251f474c1c6830463a4` | `vendor/architecture/chroma` |
| Memory & Knowledge | [haystack](https://github.com/deepset-ai/haystack) | https://github.com/deepset-ai/haystack | `f1e61b59f66b0a8524447238e47d55b1d5160dec` | `vendor/architecture/haystack` |
| Memory & Knowledge | [ragflow](https://github.com/infiniflow/ragflow) | https://github.com/infiniflow/ragflow | `58035bdfe108a7fad53c8a97d9d51c130aca5b83` | `vendor/architecture/ragflow` |
| Memory & Knowledge | [syncthing](https://github.com/syncthing/syncthing) | https://github.com/syncthing/syncthing | `bb19c017ae672b766338e21ab8c4d8ef6024fae3` | `vendor/architecture/syncthing` |
| Memory & Knowledge | [nextcloud](https://github.com/nextcloud/server) | https://github.com/nextcloud/server | `fc886aac1bb70a36f813c941b2c05c83bd2a5aaa` | `vendor/architecture/nextcloud` |
| Memory & Knowledge | [minio](https://github.com/minio/minio) | https://github.com/minio/minio | `7aac2a2c5b7c882e68c1ce017d8256be2feea27f` | `vendor/architecture/minio` |
| Memory & Knowledge | [seaweedfs](https://github.com/seaweedfs/seaweedfs) | https://github.com/seaweedfs/seaweedfs | `1f61097d4d2c350665c12153adeea66301e3d077` | `vendor/architecture/seaweedfs` |
| Memory & Knowledge | [postgresql](https://github.com/postgres/postgres) | https://github.com/postgres/postgres | `ceae3099da7b43d1130267f6904da3c22f1b49eb` | `vendor/architecture/postgresql` |
| Memory & Knowledge | [sqlite](https://github.com/sqlite/sqlite) | https://github.com/sqlite/sqlite | `7936c5107fa4081c347852dc84054a7bb5c5fbe3` | `vendor/architecture/sqlite` |
| Tools & Integrations | [n8n](https://github.com/n8n-io/n8n) | https://github.com/n8n-io/n8n | `8bff5da5a29abe99fb5b3ba1b90035bf3040e49e` | `vendor/architecture/n8n` |
| Tools & Integrations | [node-red](https://github.com/node-red/node-red) | https://github.com/node-red/node-red | `d9644c41beb0d90d1cbf9375646e4259551182af` | `vendor/architecture/node-red` |
| Tools & Integrations | [activepieces](https://github.com/activepieces/activepieces) | https://github.com/activepieces/activepieces | `f7255d096051a44871c6000b7beff3ab7ac2a36f` | `vendor/architecture/activepieces` |
| Tools & Integrations | [windmill](https://github.com/windmill-labs/windmill) | https://github.com/windmill-labs/windmill | `75ee497011dca076de0923ded9da8e23e08bfb84` | `vendor/architecture/windmill` |
| Tools & Integrations | [mcp-python](https://github.com/modelcontextprotocol/python-sdk) | https://github.com/modelcontextprotocol/python-sdk | `9972c21aa42054fb1450c5fc614761ed11847ec6` | `vendor/architecture/mcp-python` |
| Tools & Integrations | [mcp-typescript](https://github.com/modelcontextprotocol/typescript-sdk) | https://github.com/modelcontextprotocol/typescript-sdk | `b65426158ed9f29aea8ef3dc09ca22d7d9d6f970` | `vendor/architecture/mcp-typescript` |
| Orchestration & Logic | [temporal](https://github.com/temporalio/temporal) | https://github.com/temporalio/temporal | `34f6679d2f5e09755a16a715a73bfec92486cd83` | `vendor/architecture/temporal` |
| Orchestration & Logic | [prefect](https://github.com/PrefectHQ/prefect) | https://github.com/PrefectHQ/prefect | `c3496c2ad603d994de162cd5db954219d3a5ef3c` | `vendor/architecture/prefect` |
| Orchestration & Logic | [airflow](https://github.com/apache/airflow) | https://github.com/apache/airflow | `4e52a36e81a430e77948f30ce8b9add3042cf30e` | `vendor/architecture/airflow` |
| Orchestration & Logic | [dagster](https://github.com/dagster-io/dagster) | https://github.com/dagster-io/dagster | `7bd9909d0a58b568fa1ad4761daea5bc760a3873` | `vendor/architecture/dagster` |
| Orchestration & Logic | [flyte](https://github.com/flyteorg/flyte) | https://github.com/flyteorg/flyte | `ab13136dd2e3a0e6b2a37011183d9e091ef6ac5c` | `vendor/architecture/flyte` |
| Guardrails & Safety | [nemo-guardrails](https://github.com/NVIDIA/NeMo-Guardrails) | https://github.com/NVIDIA/NeMo-Guardrails | `c99d5991066ee2b7f5e7318605ca8164d0cbc831` | `vendor/architecture/nemo-guardrails` |
| Guardrails & Safety | [guardrails-ai](https://github.com/guardrails-ai/guardrails) | https://github.com/guardrails-ai/guardrails | `06d0ff2c5f9bcb493d976b76f885e37e41ce845d` | `vendor/architecture/guardrails-ai` |
| Guardrails & Safety | [llama-guard](https://github.com/meta-llama/PurpleLlama) | https://github.com/meta-llama/PurpleLlama | `4be64c3a24442b51c76175e6ec67722cc3f5fe38` | `vendor/architecture/llama-guard` |
| Guardrails & Safety | [rebuff](https://github.com/protectai/rebuff) | https://github.com/protectai/rebuff | `4d2fe064abf164e7381556d23e48e210080f8afa` | `vendor/architecture/rebuff` |
| Observability & Debugging | [opentelemetry](https://github.com/open-telemetry/opentelemetry-python) | https://github.com/open-telemetry/opentelemetry-python | `cfad5ebf227735da5ca964054f11891334ea8e2c` | `vendor/architecture/opentelemetry` |
| Observability & Debugging | [prometheus](https://github.com/prometheus/prometheus) | https://github.com/prometheus/prometheus | `b0f312ba48c9d31dad04e7014bfb0fa300153a07` | `vendor/architecture/prometheus` |
| Observability & Debugging | [grafana](https://github.com/grafana/grafana) | https://github.com/grafana/grafana | `93cdf6559b749520be0ce4b597781363a286da4d` | `vendor/architecture/grafana` |
| Observability & Debugging | [loki](https://github.com/grafana/loki) | https://github.com/grafana/loki | `1c85d0705a6fd6536a5abd488af2da06217d840e` | `vendor/architecture/loki` |
| Observability & Debugging | [jaeger](https://github.com/jaegertracing/jaeger) | https://github.com/jaegertracing/jaeger | `aceb434cb586ecefe13706707279d49ec4b94fa2` | `vendor/architecture/jaeger` |
| Observability & Debugging | [sentry](https://github.com/getsentry/sentry) | https://github.com/getsentry/sentry | `e77b1c23cbdc4c49fdfbe81453a86758ce88028a` | `vendor/architecture/sentry` |
| Observability & Debugging | [langfuse](https://github.com/langfuse/langfuse) | https://github.com/langfuse/langfuse | `4dbad957e681d5e5799365e005afe3e81b7677de` | `vendor/architecture/langfuse` |
| Observability & Debugging | [phoenix](https://github.com/Arize-ai/phoenix) | https://github.com/Arize-ai/phoenix | `72daf48aaedf7038eb7e00dc0a6ff4505701830c` | `vendor/architecture/phoenix` |
| Observability & Debugging | [helicone](https://github.com/Helicone/helicone) | https://github.com/Helicone/helicone | `1da15220a86ea5b5bb5ab88a108897d39196a6fb` | `vendor/architecture/helicone` |
| Deployment & Infrastructure | [moby](https://github.com/moby/moby) | https://github.com/moby/moby | `f29c5d800786939e0438ea462545a0fe3ecbdb8d` | `vendor/architecture/moby` |
| Deployment & Infrastructure | [podman](https://github.com/containers/podman) | https://github.com/containers/podman | `2962afff4151134a70693c3c2cd1603e7e1b427c` | `vendor/architecture/podman` |
| Deployment & Infrastructure | [kubernetes](https://github.com/kubernetes/kubernetes) | https://github.com/kubernetes/kubernetes | `e5f62fbfa6d9e9924a4211ef20bbef72db4a104a` | `vendor/architecture/kubernetes` |
| Deployment & Infrastructure | [k3s](https://github.com/k3s-io/k3s) | https://github.com/k3s-io/k3s | `0829b75caaf54f383531dc9a5d91cc75c09828b0` | `vendor/architecture/k3s` |
| Deployment & Infrastructure | [bitwarden](https://github.com/bitwarden/server) | https://github.com/bitwarden/server | `77bb391404e40ffecc74ef7002c49f664e0c4289` | `vendor/architecture/bitwarden` |
| Deployment & Infrastructure | [vaultwarden](https://github.com/dani-garcia/vaultwarden) | https://github.com/dani-garcia/vaultwarden | `eb212e23fad88e6136723f43e5b73543fa7026d3` | `vendor/architecture/vaultwarden` |
| Deployment & Infrastructure | [openbao](https://github.com/openbao/openbao) | https://github.com/openbao/openbao | `14b794f8dd0e43f9aaf6f3a605a77248b229ff8a` | `vendor/architecture/openbao` |
| Deployment & Infrastructure | [gitea](https://github.com/go-gitea/gitea) | https://github.com/go-gitea/gitea | `c0ceea2f8f2e37101161511c4210ea07c0679227` | `vendor/architecture/gitea` |
| Monitor & Improve | [netdata](https://github.com/netdata/netdata) | https://github.com/netdata/netdata | `47d392151b8b63e079cdeda02043731900944f03` | `vendor/architecture/netdata` |
| Monitor & Improve | [glances](https://github.com/nicolargo/glances) | https://github.com/nicolargo/glances | `06f6adb7a4140691eb08b70bd54e51487a1ecabd` | `vendor/architecture/glances` |
| Monitor & Improve | [deepeval](https://github.com/confident-ai/deepeval) | https://github.com/confident-ai/deepeval | `1e4f9e6e9f0bdf01a88f9e4d69d0eb5d0de634c1` | `vendor/architecture/deepeval` |
| Monitor & Improve | [ragas](https://github.com/explodinggradients/ragas) | https://github.com/explodinggradients/ragas | `298b68274234c060deacab3cf5fb52aa3a20e885` | `vendor/architecture/ragas` |
| Monitor & Improve | [promptfoo](https://github.com/promptfoo/promptfoo) | https://github.com/promptfoo/promptfoo | `253e7aa83e704b0edfb7c9b1df1f8850ad5f09cb` | `vendor/architecture/promptfoo` |
| Monitor & Improve | [trulens](https://github.com/truera/trulens) | https://github.com/truera/trulens | `a2387e1a2783b1ac9356059363198af59c566ca9` | `vendor/architecture/trulens` |
| Monitor & Improve | [openai-evals](https://github.com/openai/evals) | https://github.com/openai/evals | `8eac7a7de5215c907fbddc30efdaf316913eccdd` | `vendor/architecture/openai-evals` |

These are shallow/sparse reference snapshots selected for architecture research. They are not runtime dependencies.

## 3. Package-only integrations

| Package/project | Source | Installed as | Role |
|---|---|---|---|
| [browser-use](https://github.com/browser-use/browser-use) | https://github.com/browser-use/browser-use | Python dependency | Browser automation agent |
| [Crawl4AI](https://github.com/unclecode/crawl4ai) | https://github.com/unclecode/crawl4ai | Python dependency | Local web crawling/Markdown ingestion |
| [Playwright](https://github.com/microsoft/playwright) | https://github.com/microsoft/playwright | Python dependency | Browser automation engine |

These were requested as integrations but are installed through `requirements.txt`; they are not full vendored clones.

## 4. Researched but not cloned

| Project | Source |
|---|---|
| [OpenClaw](https://github.com/openclaw/openclaw) | https://github.com/openclaw/openclaw |
| [assistant](https://github.com/cedricziel/assistant) | https://github.com/cedricziel/assistant |
| [rezaulhreza/jarvis](https://github.com/rezaulhreza/jarvis) | https://github.com/rezaulhreza/jarvis |
| [Nanobot](https://github.com/HKUDS/nanobot) | https://github.com/HKUDS/nanobot |
| [IronClaw](https://github.com/nearai/ironclaw) | https://github.com/nearai/ironclaw |
| [Moltis](https://github.com/moltis-org/moltis) | https://github.com/moltis-org/moltis |
| [LongMemory](https://github.com/CaviraOSS/LongMemory) | https://github.com/CaviraOSS/LongMemory |

These projects were compared for architecture and security patterns only. Jarvis was not replaced by them.

## Important exclusions

- No paid API provider or API key was added.
- Ollama and model weights are installed separately by the user; only Ollama source/reference metadata is listed here.
- ECC was used as an engineering/self-review pattern; no separate ECC repository was cloned.
- OpenAI Evals is a reference snapshot only; no OpenAI API is configured.

## Source manifests

- `vendor/ARCHITECTURE_SOURCES.md` — human-readable pinned architecture table.
- `vendor/ARCHITECTURE_SOURCES.json` — machine-readable architecture manifest.
- `vendor/AGENT_ECOSYSTEM_PROVENANCE.json` — ecosystem commit/license provenance.
- `vendor/OPENWOLF_PROVENANCE.json` — OpenWolf provenance.
- `vendor/OpenSpace.PROVENANCE.json` — OpenSpace provenance.
