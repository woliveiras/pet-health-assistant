"""Non-authoritative clinic guidance, never used to grant a booking."""

import re
import sqlite3
from contextlib import closing
from functools import cached_property
from importlib.util import find_spec
from pathlib import Path
from typing import Protocol

DOCUMENTS = {
    "arrival": "For check-in, bring the pet's appointment reference to reception.",
    "records": "For a vaccination record copy, ask the records desk for a signed export.",
    "schedule": "For rescheduling exceptions, contact reception. Check notice with the booking service.",
}
STOP_WORDS = frozenset(
    "a an and are at can do for how i in is my of or s the to what where with".split()
)


class KnowledgeRepository(Protocol):
    def search(self, question: str) -> dict[str, str]: ...


class SQLiteKnowledgeRepository:
    """A connection-local FTS index for the three static English notes."""

    def __init__(self):
        with closing(sqlite3.connect(":memory:")) as db:
            try:
                db.execute(
                    "CREATE VIRTUAL TABLE notes USING fts5(id UNINDEXED, body, tokenize='porter unicode61')"
                )
            except sqlite3.OperationalError as exc:
                if "no such module: fts5" not in str(exc):
                    raise
                raise RuntimeError(
                    "SQLite FTS5 is required. Use a Python build with FTS5 enabled."
                ) from exc
            db.executemany("INSERT INTO notes VALUES (?, ?)", DOCUMENTS.items())
            db.commit()
            self._index = db.serialize()

    def search(self, question: str) -> dict[str, str]:
        # Bind a literal search expression. User text must never supply FTS operators.
        tokens = re.findall(r"[^\W_]+", question[:1024].casefold())
        words = [word for word in dict.fromkeys(tokens) if word not in STOP_WORDS][:32]
        if not words:
            return {}
        expression = " OR ".join(f'"{word}"' for word in words)
        # LangGraph may dispatch tools on different threads.
        with closing(sqlite3.connect(":memory:")) as db:
            db.deserialize(self._index)
            return dict(
                db.execute(
                    "SELECT id, body FROM notes WHERE notes MATCH ? ORDER BY rank, id LIMIT 2",
                    (expression,),
                )
            )


class ChromaKnowledgeRepository:
    def __init__(self, path: Path):
        if find_spec("chromadb") is None:
            raise RuntimeError(
                "ChromaDB is optional. Run make setup-retrieval and use uv run --project agent --locked --extra retrieval."
            )
        self.path = path

    @cached_property
    def collection(self):
        import chromadb
        from chromadb.config import Settings

        client = chromadb.PersistentClient(
            path=str(self.path),
            settings=Settings(
                anonymized_telemetry=False,
                chroma_api_impl="chromadb.api.rust.RustBindingsAPI",
            ),
        )
        docs = client.get_or_create_collection("clinic_v1")
        if not docs.count():
            docs.upsert(ids=list(DOCUMENTS), documents=list(DOCUMENTS.values()))
        return docs

    def search(self, question: str) -> dict[str, str]:
        if not question.strip():
            return {}
        result = self.collection.query(query_texts=[question], n_results=2)
        return dict(zip(result["ids"][0], result["documents"][0], strict=True))


def repository(data: Path, backend: str = "sqlite") -> KnowledgeRepository:
    if backend == "sqlite":
        return SQLiteKnowledgeRepository()
    if backend == "chroma":
        return ChromaKnowledgeRepository(data / "chroma")
    raise ValueError(f"Unknown knowledge backend: {backend}")
