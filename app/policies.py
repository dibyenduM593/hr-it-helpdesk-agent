"""RAG: load the policy documents into pgvector, and search them."""
import asyncio
from functools import cache
from pathlib import Path

import psycopg
from fastembed import TextEmbedding
from pgvector import Vector
from pgvector.psycopg import register_vector_async

from app.config import AGENT_DATABASE_URL, EMBED_MODEL

POLICY_DIR = Path(__file__).parent.parent / "policies"
TOP_K = 4


def split_policy(path: Path) -> list[tuple[str, str]]:
    """One chunk per "## " section, so a rule is never cut in half."""
    sections = path.read_text(encoding="utf-8").split("\n## ")[1:]
    chunks = []
    for section in sections:
        heading, body = section.split("\n", 1)
        chunks.append((f"{path.stem}: {heading.strip()}", body.strip()))
    return chunks


@cache
def embedding_model() -> TextEmbedding:
    return TextEmbedding(EMBED_MODEL)


async def embed(texts: list[str]) -> list[Vector]:
    """Turn each text into 384 numbers. In a thread, so other requests are not held up."""
    vectors = await asyncio.to_thread(lambda: list(embedding_model().embed(texts)))
    return [Vector(vector) for vector in vectors]


async def ingest() -> int:
    """Embed and store every policy section. Does nothing if the documents have not changed."""
    chunks = [chunk for path in sorted(POLICY_DIR.glob("*.md")) for chunk in split_policy(path)]
    async with await psycopg.AsyncConnection.connect(AGENT_DATABASE_URL) as conn:
        await register_vector_async(conn)
        stored = await (await conn.execute("SELECT source, content FROM policy_chunks")).fetchall()
        if set(stored) == set(chunks):
            return len(chunks)
        # The heading is embedded with the text because it often holds the key word.
        vectors = await embed([f"{source}\n{body}" for source, body in chunks])
        await conn.execute("DELETE FROM policy_chunks")
        for (source, body), vector in zip(chunks, vectors, strict=True):
            await conn.execute(
                "INSERT INTO policy_chunks (source, content, embedding) VALUES (%s, %s, %s)",
                (source, body, vector),
            )
    return len(chunks)


async def search(query: str) -> list[dict]:
    """The policy sections closest in meaning to the query, best first."""
    [vector] = await embed([query])
    async with await psycopg.AsyncConnection.connect(AGENT_DATABASE_URL) as conn:
        await register_vector_async(conn)
        rows = await (
            await conn.execute(
                "SELECT source, content, 1 - (embedding <=> %s) AS similarity "
                "FROM policy_chunks ORDER BY embedding <=> %s LIMIT %s",
                (vector, vector, TOP_K),
            )
        ).fetchall()
    return [{"source": s, "content": c, "similarity": round(sim, 3)} for s, c, sim in rows]


if __name__ == "__main__":
    print(f"{asyncio.run(ingest())} policy sections ready")
