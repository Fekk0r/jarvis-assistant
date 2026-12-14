"""Tiny local vector store using SQLite + pure-Python cosine similarity.

This covers the vector-store part of the architecture without Pinecone,
Weaviate, Qdrant, Milvus, or any hosted service.
"""
from __future__ import annotations

import json
import math
import sqlite3
import threading
from pathlib import Path
from typing import Any


class LocalVectorStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._lock = threading.RLock()
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS vectors (id TEXT PRIMARY KEY, text TEXT NOT NULL, vector TEXT NOT NULL, metadata TEXT NOT NULL)")
            db.commit()

    def _connect(self):
        db = sqlite3.connect(self.path, check_same_thread=False)
        db.row_factory = sqlite3.Row
        return db

    def upsert(self, item_id: str, text: str, vector: list[float], metadata: dict[str, Any] | None = None) -> None:
        values = [float(value) for value in vector]
        if not values:
            raise ValueError("vector must not be empty")
        with self._lock, self._connect() as db:
            db.execute(
                "INSERT INTO vectors(id,text,vector,metadata) VALUES(?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET text=excluded.text, vector=excluded.vector, metadata=excluded.metadata",
                (str(item_id), str(text), json.dumps(values), json.dumps(metadata or {}, ensure_ascii=False)),
            )
            db.commit()

    def search(self, vector: list[float], limit: int = 5) -> list[dict[str, Any]]:
        query = [float(value) for value in vector]
        if not query:
            return []
        scored = []
        with self._lock, self._connect() as db:
            rows = db.execute("SELECT id,text,vector,metadata FROM vectors").fetchall()
        for row in rows:
            candidate = json.loads(row["vector"])
            if len(candidate) != len(query):
                continue
            denominator = math.sqrt(sum(x * x for x in query)) * math.sqrt(sum(x * x for x in candidate))
            score = sum(a * b for a, b in zip(query, candidate)) / denominator if denominator else 0.0
            scored.append({"id": row["id"], "text": row["text"], "score": score, "metadata": json.loads(row["metadata"])})
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[: max(1, int(limit))]
