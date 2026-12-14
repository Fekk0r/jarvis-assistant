# OpenWolf integration

Jarvis vendors `cytostack/openwolf` at commit
`06ed8813efb27ced3523467ef594d64c9caf45a8` under its AGPL-3.0-only license.
OpenWolf provides portable project memory, context governance, hook health,
and local token measurement for coding-agent harnesses.

## Jarvis behavior

The integration is deliberately reference-only by default:

- `core/openwolf_gateway.py` reports the pinned source and searches its local
  Markdown documentation.
- `plugins/openwolf.py` provides `openwolf status` and `search openwolf docs
  for <topic>`.
- Jarvis never runs `npm`, `pnpm`, the OpenWolf daemon, `openwolf init`, or hook
  installation automatically.
- No hosted model, paid API, telemetry service, or API key is configured.
- The vendored Node.js runtime remains available for an explicit future
  Windows setup after its Node.js 20+ requirement is reviewed.

This keeps OpenWolf's local memory/context ideas available without replacing
Jarvis's Python runtime or silently modifying another agent's project.
