# Unified agent ecosystem

This checkout pins five additional open-source projects from GitHub. Jarvis
uses them together through `core/agent_ecosystem.py` and
`plugins/agent_ecosystem.py` without automatically starting servers, logging
into remote services, downloading release binaries, or enabling paid APIs.

| Project | Commit | License | Jarvis role |
| --- | --- | --- | --- |
| [Reef](https://github.com/diepzee/reef) | `4cba8867e406fd8352c8783a5505e8d1a422b656` | AGPL-3.0-or-later | Optional shared Markdown memory over MCP; auth/invitation required |
| [Agency Agents](https://github.com/msitarzewski/agency-agents) | `ad9264e309bd5e5422c04784372d7841b1e5d604` | MIT | Local specialist agent-persona library |
| [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp) | `339b3f4097aa6ede22fc382ab7fd320d93c498b8` | MIT | Optional local code knowledge graph over stdio |
| [Orca](https://github.com/stablyai/orca) | `c6a72169843ececf3a21da370ac50c5c5a4e6462` | MIT | Parallel-agent/worktree ADE reference and skills |
| [OpenMontage](https://github.com/calesthio/OpenMontage) | `08e2151fa02de28a5d6a312b3d575692bf147ad7` | AGPL-3.0-or-later | Local video-production skills/tools and pipeline reference |

The largest generated/vendor payloads were intentionally excluded from the
vendored snapshot to keep Jarvis within the repository artifact budget:
Codebase Memory's compiled grammar corpus/embedding payload, Orca's desktop
renderer/resources, and OpenMontage demo media. The upstream source URLs and
exact commits remain pinned in `vendor/AGENT_ECOSYSTEM_PROVENANCE.json`; full
upstream clones remain the authoritative source when those payloads are
needed.

Commands exposed by Jarvis:

- `agent ecosystem status`
- `search agent skills for <topic>`
- `search agency agents for <topic>`
- `search openmontage skills for <topic>`

Cloud Reef and local Codebase Memory MCP targets are descriptive only. They
must be enabled explicitly after Windows prerequisites and credentials (if
any) are configured.
