import json
import urllib.error
import urllib.request
from pathlib import Path

import chromadb

URL = "http://127.0.0.1:11434/api/embed"

def embed(texts):
    request = urllib.request.Request(
        URL,
        data=json.dumps({"model": "embeddinggemma", "input": texts}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Ollama embeddings returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            "Cannot connect to local Ollama. Start Ollama and run: ollama pull embeddinggemma"
        ) from exc
    vectors = payload.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise RuntimeError("Ollama returned an unexpected embeddings response.")
    return vectors

client = chromadb.PersistentClient(
    path=str(Path("data") / "knowledge_base_test")
)

collection = client.get_or_create_collection(
    name="tsuki_test",
    metadata={"hnsw:space": "cosine"}
)

documents = [
    "Tsuki is a local AI assistant for Windows.",
    "ChromaDB stores vector embeddings for semantic search."
]

collection.upsert(
    ids=["tsuki_info", "chromadb_info"],
    documents=documents,
    embeddings=embed(documents)
)

query = "What is Tsuki?"
results = collection.query(
    query_embeddings=embed([query]),
    n_results=1
)

print("Ollama Embeddings: OK")
print("ChromaDB Storage: OK")
print("Search Result:", results["documents"][0][0])
