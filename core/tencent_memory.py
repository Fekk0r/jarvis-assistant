"""TencentDB Agent Memory -- a native Python port of the layered-memory
design from github.com/TencentCloud/TencentDB-Agent-Memory (MIT,
vendored under vendor/TencentDB-Agent-Memory).

The original is a TypeScript/Node engine; this module reproduces its
core idea on top of Jarvis's existing SQLite memory + local Ollama
embeddings, no Node/Docker needed:

  L0 raw conversations -> episodes (category 'conversation'), full text kept
  L1 atomic facts      -> facts (source 'l1'), dedup'd, extracted from L0
  L2 scenes            -> scenes table (recurring patterns, clustered L1)
  L3 persona           -> personas table (synthesized user profile)

Recall is hybrid and top-down: keyword (SQLite LIKE) + embedding cosine,
fused with Reciprocal Rank Fusion (RRF, k=60), composed persona ->
scenes -> facts -> raw, so the agent reads structure first and drills
into evidence only when needed.
"""
import json
import re
import threading

from core.logging_utils import add_log

RRF_K = 60


def rrf_fuse(rankings, k=RRF_K):
    """Fuse several ranked result sets with Reciprocal Rank Fusion.
    `rankings` is a list of dicts {doc_id: rank} with 1-based ranks.
    Returns {doc_id: fused_score}."""
    scores = {}
    for ranking in rankings:
        for doc_id, rank in ranking.items():
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return scores


def llm_extract_facts(text: str, limit: int = 8):
    """Extract atomic facts from a conversation turn using the local LLM.
    Returns a list of fact strings, or [] if the LLM is unreachable (so
    callers can fall back to no-op / heuristic)."""
    import core.llm_reasoner as llm_reasoner
    reply = llm_reasoner._chat(
        [
            {"role": "system", "content": (
                "Extract the user's durable, atomic facts from this "
                "conversation turn (preferences, names, constraints, "
                "commitments). One short sentence each, no speculation, "
                "no pronouns without referent. Respond with strict JSON: "
                '{"facts": ["...", "..."]}. No markdown.'
            )},
            {"role": "user", "content": text},
        ],
        model=llm_reasoner.model_for("intent"),
        timeout=30,
        options={"num_ctx": 2048, "temperature": 0.0},
    )
    if not reply:
        return []
    cleaned = reply.strip().strip("`")
    if cleaned.lower().startswith("json"):
        cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
        facts = parsed.get("facts", []) if isinstance(parsed, dict) else []
        return [str(f).strip() for f in facts if str(f).strip()][:limit]
    except json.JSONDecodeError:
        add_log("memory", f"Could not parse L1 fact JSON: {reply[:200]}")
        return []


class LayeredMemory:
    def __init__(self, memory, extractor=None):
        """`extractor(text) -> list[str]` turns a conversation turn into
        atomic facts (L1). Defaults to llm_extract_facts (Ollama)."""
        self.memory = memory
        self.extractor = extractor if extractor is not None else llm_extract_facts
        self._l0_since_l1 = 0

    # ------------------------------------------------------------- L0
    def record(self, role: str, text: str):
        """Append a raw conversation turn (L0). Returns the episode id."""
        return self.memory.log_episode(
            str(text), category="conversation", payload={"role": str(role)}
        )

    # ------------------------------------------------------------- L1
    def extract_l1(self, recent: int = 20):
        """Extract atomic facts from recent L0 turns and store them as
        L1 facts (source 'l1'). Returns the newly stored facts."""
        episodes = self.memory.recent_episodes(limit=recent, category="conversation")
        if not episodes:
            return []
        facts = []
        for ep in episodes:
            try:
                extracted = self.extractor(ep["summary"]) or []
            except Exception as e:
                add_log("memory", f"L1 extraction failed: {e}")
                extracted = []
            facts.extend(str(f).strip() for f in extracted if str(f).strip())

        # Dedup by normalized text, against both this batch and facts
        # already stored (Tencent's L1 enableDedup).
        existing = {
            re.sub(r"\s+", " ", f["key"].lower()).strip(" .")
            for f in self.memory.list_facts(source="l1", limit=1000)
        }
        seen = set()
        fresh = []
        for f in facts:
            key = re.sub(r"\s+", " ", f.lower()).strip(" .")
            if key and key not in seen and key not in existing:
                seen.add(key)
                fresh.append(f)
        for f in fresh:
            self.memory.remember_fact(f, "true", source="l1", confidence=0.6)
        if fresh:
            add_log("memory", f"L1: stored {len(fresh)} fact(s).")
        return fresh

    # ------------------------------------------------------------- L2
    def build_scenes(self):
        """Cluster L1 facts into recurring-scenario scenes (L2). Simple
        keyword-overlap clustering -- faithful in spirit, cheap in cost."""
        facts = self.memory.list_facts(source="l1", limit=200)
        if not facts:
            return []
        tokens_of = {}
        for f in facts:
            toks = {t for t in re.findall(r"[a-z0-9]{3,}", f["key"].lower())
                    if t not in _STOP}
            tokens_of[f["key"]] = toks

        scenes = {}
        for f in facts:
            matched = False
            for name in scenes:
                if tokens_of[f["key"]] & scenes[name]["tokens"]:
                    scenes[name]["tokens"] |= tokens_of[f["key"]]
                    scenes[name]["members"].append(f["key"])
                    matched = True
                    break
            if not matched:
                name = _scene_name(f["key"])
                scenes[name] = {"tokens": set(tokens_of[f["key"]]),
                                "members": [f["key"]]}

        created = []
        for name, s in scenes.items():
            if len(s["members"]) < 2:
                continue  # a scene needs a pattern, not a single fact
            summary = _summarize_members(s["members"])
            keywords = sorted(s["tokens"])[:10]
            self.memory.add_scene(name, summary, keywords=keywords)
            created.append(name)
        if created:
            add_log("memory", f"L2: built {len(created)} scene(s).")
        return created

    # ------------------------------------------------------------- L3
    def build_persona(self):
        """Synthesize the user persona (L3) from scenes + facts. A
        deterministic template keeps it working without an LLM."""
        scenes = self.memory.list_scenes(limit=20)
        facts = self.memory.list_facts(source="l1", limit=100)
        lines = ["# User persona (auto-generated)"]
        if scenes:
            lines.append("\n## Recurring scenarios")
            lines.extend(f"- {s['name']}: {s['summary']}" for s in scenes)
        if facts:
            lines.append("\n## Known facts")
            lines.extend(f"- {f['key']}" for f in facts[:40])
        if len(lines) == 1:
            return None
        markdown = "\n".join(lines)
        self.memory.set_persona(markdown)
        add_log("memory", "L3: persona updated.")
        return markdown

    # ---------------------------------------------------------- recall
    def recall(self, query: str, limit: int = 5):
        """Hybrid recall (keyword + embedding fused with RRF), top-down.
        Returns an ordered list of {'type': ..., 'text': ...}."""
        if not query or not query.strip():
            return []

        kw_rank, sem_rank = {}, {}
        # Keyword pass (ranked by position in each source list).
        kw_sources = []
        for f in self.memory.search_facts(query, limit=10):
            kw_sources.append((f"fact:{f['key']}", f['key']))
        for s in self.memory.search_scenes(query, limit=5):
            kw_sources.append((f"scene:{s['name']}", s['summary']))
        for i, (rid, text) in enumerate(kw_sources, start=1):
            kw_rank[rid] = i

        # Semantic pass via local embeddings, when available.
        if getattr(self.memory, "embedder", None) is not None:
            for kind in ("fact", "episode"):
                try:
                    hits = self.memory.semantic_search(query, kind=kind, limit=10)
                except Exception:
                    continue
                for i, item in enumerate(hits, start=1):
                    rid = f"{kind}:{item.get('key') or item.get('id')}"
                    sem_rank[rid] = i

        fused = rrf_fuse([kw_rank, sem_rank])
        ordered = sorted(fused.items(), key=lambda p: p[1], reverse=True)

        out = []
        for rid, _score in ordered:
            kind, _, key = rid.partition(":")
            if kind == "fact":
                fact = self.memory.recall_fact(key)
                if fact:
                    out.append({"type": "fact", "text": f"{fact['key']}: {fact['value']}"})
            elif kind == "scene":
                out.append({"type": "scene", "text": key})
            elif kind == "episode":
                ep = self.memory.get_episode(int(key))
                if ep:
                    out.append({"type": "conversation", "text": ep["summary"]})
            if len(out) >= limit:
                break
        return out

    # ------------------------------------------------- context compose
    def compose_context(self, query: str, limit: int = 5):
        """Build the top-down memory block injected before answering:
        persona -> scenes -> facts -> recent raw."""
        parts = []
        persona = self.memory.get_persona()
        if persona:
            parts.append(persona["markdown"])

        recalled = self.recall(query, limit=limit)
        facts = [r["text"] for r in recalled if r["type"] == "fact"]
        scenes = [r["text"] for r in recalled if r["type"] == "scene"]
        convos = [r["text"] for r in recalled if r["type"] == "conversation"]
        if scenes:
            parts.append("Scenes: " + "; ".join(scenes))
        if facts:
            parts.append("Facts: " + "; ".join(facts))
        if convos:
            parts.append("Recent: " + "; ".join(convos))
        return "\n".join(parts) if parts else ""

    # ------------------------------------------------------- triggers
    def on_turn(self, role: str, text: str, l1_every_n: int = 5):
        """Record a turn and, every `l1_every_n` turns, kick off L1/L2/L3
        distillation in a background thread (it may call the LLM)."""
        self.record(role, text)
        self._l0_since_l1 += 1
        if self._l0_since_l1 < l1_every_n:
            return
        self._l0_since_l1 = 0
        threading.Thread(
            target=self._distill, kwargs={"recent": max(l1_every_n * 4, 8)},
            daemon=True,
        ).start()

    def _distill(self, recent: int = 20):
        try:
            self.extract_l1(recent=recent)
            self.build_scenes()
            self.build_persona()
        except Exception as e:
            add_log("memory", f"layered distillation failed: {e}")


_STOP = {
    "the", "and", "for", "that", "with", "this", "from", "was", "are",
    "have", "has", "you", "your", "not", "but", "they", "them", "his",
    "her", "will", "would", "can", "could", "should", "about", "into",
    "over", "under", "than", "then", "when", "what", "where", "which",
}


def _scene_name(fact_key: str) -> str:
    toks = [t for t in re.findall(r"[a-z0-9]{3,}", fact_key.lower()) if t not in _STOP]
    if not toks:
        return fact_key.lower()[:32]
    return "_".join(toks[:3])


def _summarize_members(members) -> str:
    shown = members[:5]
    text = "; ".join(shown)
    if len(members) > 5:
        text += f" (+{len(members) - 5} more)"
    return text[:240]
