# OpenSpace in Jarvis

This is a vendored snapshot of [HKUDS/OpenSpace](https://github.com/HKUDS/OpenSpace),
commit `38277815ed44a53d757973c2bc4454c3b6426698` on `main`, under the MIT
license. The upstream Python package requires Python 3.12+.

Jarvis keeps OpenSpace optional and local-first:

- `core/openspace_gateway.py` provides dependency-light local `SKILL.md`
  discovery/search and a health report.
- `plugins/openspace.py` exposes `openspace status` and
  `search openspace skills for <topic>` without starting a server.
- `openspace-mcp` is not started automatically. `mcp_command()` returns the
  explicit command for a future Windows installation after dependencies are
  installed.
- Cloud mode is hard-coded off in the Jarvis bridge; no paid API or cloud key
  is required for local search.

The upstream `assets/`, `benchmarks/`, and `examples/` directories were removed
from this vendored snapshot to keep the Windows-first repository lightweight.
The OpenSpace runtime package, host skills, apps, tests, configuration, README,
and license remain available under this directory.
