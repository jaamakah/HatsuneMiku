from __future__ import annotations
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from ai_desktop_hub.config import DATA_DIR, OLLAMA_BASE_URL
    from ai_desktop_hub.services.knowledge_base import KnowledgeBaseService
except Exception as exc:
    print("Could not import Tsuki services.")
    print("Extract this pack into the root of the Tsuki source project, beside main.py.")
    print(f"Details: {exc}")
    raise SystemExit(1)

PACK_DIR = PROJECT_ROOT / "knowledge_pack"
if not PACK_DIR.is_dir():
    print(f"Knowledge folder not found: {PACK_DIR}")
    raise SystemExit(1)

files = sorted(
    p for p in PACK_DIR.glob("*.md")
    if p.name != "00_START_HERE_AR.md"
)
if not files:
    print("No Markdown knowledge files found.")
    raise SystemExit(1)

print("Tsuki Knowledge Pack importer")
print(f"Files: {len(files)}")
print(f"Ollama: {OLLAMA_BASE_URL}")
print("Embedding model: embeddinggemma")
print("Indexing locally. This may take a few minutes...\n")

kb = KnowledgeBaseService(DATA_DIR / "knowledge_base", OLLAMA_BASE_URL)
ok, failed = [], []
for path in files:
    print(f"[INDEX] {path.name}", flush=True)
    try:
        result = kb.index_file(path, source_kind="curated_knowledge_pack")
        ok.append((path.name, result.get("chunks", 0)))
        print(f"        OK — {result.get('chunks', 0)} chunks", flush=True)
    except Exception as exc:
        failed.append((path.name, str(exc)))
        print(f"        FAILED — {exc}", flush=True)

print("\n===== RESULT =====")
print(f"Indexed: {len(ok)}/{len(files)}")
print(f"Chunks: {sum(chunks for _, chunks in ok)}")
if failed:
    print("\nFailed files:")
    for name, error in failed:
        print(f"- {name}: {error}")
    raise SystemExit(2)

print("\nKnowledge Pack imported successfully.")
print("Open Tsuki > Knowledge Base to confirm the sources.")
