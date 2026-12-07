from __future__ import annotations

import hashlib
import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any

from ai_desktop_hub.services.documents import DocumentReadError, read_attachment


class KnowledgeBaseError(RuntimeError):
    """A user-readable error raised by the local knowledge-base service."""


class KnowledgeBaseService:
    """Local RAG storage with deterministic on-device lexical embeddings.

    The chat model is now Gemini Live, but the user's indexed documents must not need an
    Ollama server (or be sent to Gemini merely to make search work).  These compact hashed
    embeddings keep the index, retrieval, and source texts on the PC.  They are intentionally
    a local relevance layer—not a claim of cloud-grade semantic embedding quality.
    """

    EMBEDDING_MODEL = "local-hash-v1"
    EMBEDDING_DIMENSIONS = 384
    MAX_INDEX_CHARS = 400_000
    CHUNK_SIZE = 1_200
    CHUNK_OVERLAP = 180
    MAX_DISTANCE = 0.90
    MAX_FOLDER_FILES = 2000
    MAX_FOLDER_CANDIDATES = 10000
    MAX_FOLDER_FILE_BYTES = 24 * 1024 * 1024
    INDEXABLE_EXTENSIONS = {
        ".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".markdown", ".csv", ".tsv",
        ".json", ".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".htm", ".css", ".xml",
        ".sql", ".sh", ".bat", ".ps1", ".java", ".cs", ".cpp", ".c", ".h", ".hpp",
        ".go", ".rs", ".php", ".dart", ".kt", ".swift", ".log", ".ini", ".cfg",
        ".toml", ".yaml", ".yml", ".rst", ".rtf", ".ipynb",
    }
    EXCLUDED_DIR_NAMES = {
        ".git", ".svn", ".hg", ".venv", "venv", "env", "node_modules", "__pycache__",
        ".idea", ".vscode", "appdata", "windows", "program files", "program files (x86)",
        "programdata", "$recycle.bin", "system volume information", "cache", "caches",
        "browser", "google", "mozilla", "microsoft", "credentials", "passwords",
    }
    EXCLUDED_FILE_NAMES = {
        ".env", "id_rsa", "id_ed25519", "credentials", "secrets", "passwords",
        "cookies", "login data", "web data", "local state", "history",
    }

    def __init__(self, storage_dir: str | Path, _legacy_provider: str | None = None):
        self.storage_dir = Path(storage_dir).expanduser().resolve()
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_dir = self.storage_dir / "chroma"
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        # `_legacy_provider` remains accepted for old callers, but is deliberately ignored.
        # Knowledge search no longer starts or contacts Ollama.
        self._client = None
        self._collection = None
        self._lock = RLock()

    @staticmethod
    def source_id_for(path: str | Path) -> str:
        normalized = str(Path(path).expanduser().resolve()).casefold()
        return hashlib.sha256(normalized.encode("utf-8", errors="replace")).hexdigest()[:24]

    @classmethod
    def chunk_text(cls, text: str) -> list[str]:
        text = (text or "").replace("\x00", "").strip()
        if not text:
            return []
        # Preserve paragraph boundaries where possible, then use a sliding window for long text.
        text = re.sub(r"[ \t\u00a0]+", " ", text)
        chunks: list[str] = []
        start = 0
        length = len(text)
        while start < length:
            end = min(start + cls.CHUNK_SIZE, length)
            if end < length:
                boundary = max(text.rfind("\n", start + cls.CHUNK_SIZE // 2, end),
                               text.rfind(". ", start + cls.CHUNK_SIZE // 2, end),
                               text.rfind("؟", start + cls.CHUNK_SIZE // 2, end),
                               text.rfind("?", start + cls.CHUNK_SIZE // 2, end))
                if boundary > start:
                    end = boundary + 1
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= length:
                break
            start = max(start + 1, end - cls.CHUNK_OVERLAP)
        return chunks

    def _get_collection(self):
        if self._collection is not None:
            return self._collection
        try:
            # Chroma enables anonymous product telemetry by default. Rias keeps this
            # local knowledge feature opted out explicitly, including at client level.
            os.environ["ANONYMIZED_TELEMETRY"] = "FALSE"
            import chromadb
            from chromadb.config import Settings
        except ImportError as exc:
            raise KnowledgeBaseError("ChromaDB is missing. Install the project requirements, then restart Tsuki.") from exc
        try:
            self._client = chromadb.PersistentClient(
                path=str(self.chroma_dir),
                settings=Settings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                # A new collection avoids vector-dimension conflicts with pre-migration
                # Ollama/embeddinggemma indexes. The old collection remains untouched.
                name="rias_knowledge_v1",
                metadata={"hnsw:space": "cosine"},
            )
            return self._collection
        except Exception as exc:
            raise KnowledgeBaseError(f"Could not open the local knowledge database: {exc}") from exc

    def _embed(self, texts: list[str]) -> list[list[float]]:
        """Build deterministic local embeddings without network access or model downloads.

        Token and adjacent-token hashing provides useful matching for names, commands,
        identifiers, Arabic/English phrases, and related wording while preserving privacy.
        Vectors are L2-normalized because the Chroma collection uses cosine distance.
        """
        if not texts:
            return []
        embeddings: list[list[float]] = []
        for text in texts:
            # Keep Arabic letters, Latin letters, digits, and underscore identifiers. A
            # case-folded local tokenizer works consistently without external language packs.
            tokens = re.findall(r"[\w\u0600-\u06ff]+", str(text).casefold(), flags=re.UNICODE)
            vector = [0.0] * self.EMBEDDING_DIMENSIONS
            features = list(tokens)
            features.extend(f"{left}\u241f{right}" for left, right in zip(tokens, tokens[1:]))
            for feature in features:
                if len(feature) < 2:
                    continue
                digest = hashlib.blake2b(feature.encode("utf-8", errors="replace"), digest_size=8).digest()
                slot = int.from_bytes(digest[:4], "big") % self.EMBEDDING_DIMENSIONS
                direction = 1.0 if digest[4] & 1 else -1.0
                vector[slot] += direction
            norm = math.sqrt(sum(value * value for value in vector))
            if norm:
                vector = [value / norm for value in vector]
            embeddings.append(vector)
        return embeddings

    def index_file(self, path: str | Path, source_kind: str = "file") -> dict[str, Any]:
        file_path = Path(path).expanduser().resolve()
        try:
            extracted = read_attachment(file_path, max_text_chars=self.MAX_INDEX_CHARS)
        except DocumentReadError as exc:
            raise KnowledgeBaseError(str(exc)) from exc
        text = str(extracted.get("text", "")).strip()
        if extracted.get("images") or not text:
            raise KnowledgeBaseError("This file has no indexable text. Images and scanned-only PDFs are not indexed yet.")
        chunks = self.chunk_text(text)
        if not chunks:
            raise KnowledgeBaseError("No usable text was found in this file.")

        source_id = self.source_id_for(file_path)
        indexed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            file_stat = file_path.stat()
            modified_at = str(file_stat.st_mtime)
            file_size = int(file_stat.st_size)
        except OSError:
            modified_at = "unknown"
            file_size = 0

        # Embed everything before replacing old chunks, so a failed update does not erase
        # the previously indexed copy of this source.
        embeddings: list[list[float]] = []
        batch_size = 48
        for offset in range(0, len(chunks), batch_size):
            embeddings.extend(self._embed(chunks[offset:offset + batch_size]))

        ids = [f"{source_id}:{index}" for index in range(len(chunks))]
        metadatas = [
            {
                "source_id": source_id,
                "source_name": file_path.name,
                "source_path": str(file_path),
                "chunk_index": index,
                "indexed_at": indexed_at,
                "modified_at": modified_at,
                "file_size": file_size,
                "source_kind": source_kind,
            }
            for index in range(len(chunks))
        ]
        with self._lock:
            collection = self._get_collection()
            try:
                previous = collection.get(where={"source_id": source_id}, include=["metadatas"])
                previous_ids = set(previous.get("ids") or [])
                collection.upsert(ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas)
                stale_ids = list(previous_ids.difference(ids))
                if stale_ids:
                    collection.delete(ids=stale_ids)
            except Exception as exc:
                raise KnowledgeBaseError(f"Could not save '{file_path.name}' to the knowledge base: {exc}") from exc
        return {
            "source_id": source_id,
            "name": file_path.name,
            "chunks": len(chunks),
            "characters": len(text),
            "indexed_at": indexed_at,
            "source_kind": source_kind,
            "note": (
                f"Only the first {self.MAX_INDEX_CHARS:,} characters were indexed."
                if len(text) >= self.MAX_INDEX_CHARS else ""
            ),
        }

    @classmethod
    def is_safe_folder_file(cls, path: Path) -> bool:
        """Conservative allow-list for user-selected folder indexing."""
        try:
            if path.is_symlink() or not path.is_file():
                return False
            if path.name.startswith(".") or path.name.casefold() in cls.EXCLUDED_FILE_NAMES:
                return False
            if path.suffix.casefold() not in cls.INDEXABLE_EXTENSIONS:
                return False
            if path.stat().st_size > cls.MAX_FOLDER_FILE_BYTES:
                return False
            # `path.parts` includes absolute ancestors on Windows.  A safe file chosen
            # beneath a temporary folder can legitimately have an `AppData` ancestor;
            # only reject development/private directory names that are meaningful at
            # any depth. `sync_folder` separately prunes all excluded *descendants*
            # of the user-selected root before it reaches this check.
            path_segment_exclusions = cls.EXCLUDED_DIR_NAMES.difference({
                "appdata", "windows", "program files", "program files (x86)",
                "programdata", "$recycle.bin", "system volume information",
            })
            if any(part.casefold() in path_segment_exclusions for part in path.parts):
                return False
            lowered = path.name.casefold()
            if any(token in lowered for token in ("password", "credential", "secret", "cookie", "token")):
                return False
            return True
        except OSError:
            return False

    def sync_folder(self, folder: str | Path, progress=None) -> dict[str, Any]:
        """Index new/changed supported files beneath one explicitly selected folder."""
        root = Path(folder).expanduser().resolve()
        if not root.exists() or not root.is_dir():
            raise KnowledgeBaseError(f"Selected folder does not exist: {root}")
        existing = {item["path"]: item for item in self.list_sources() if item.get("path")}
        indexed = skipped = failed = scanned = candidates = 0
        failures = []
        for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
            dirs[:] = [
                name for name in dirs
                if not name.startswith(".")
                and name.casefold() not in self.EXCLUDED_DIR_NAMES
                and not (Path(current) / name).is_symlink()
            ]
            for filename in files:
                candidates += 1
                if candidates > self.MAX_FOLDER_CANDIDATES:
                    failures.append(f"Stopped at the {self.MAX_FOLDER_CANDIDATES} file-candidate safety limit.")
                    break
                path = Path(current) / filename
                if not self.is_safe_folder_file(path):
                    skipped += 1
                    continue
                scanned += 1
                if scanned > self.MAX_FOLDER_FILES:
                    failures.append(f"Stopped at the {self.MAX_FOLDER_FILES} file safety limit.")
                    break
                try:
                    stat = path.stat()
                    prior = existing.get(str(path.resolve()))
                    if prior and str(stat.st_mtime) == str(prior.get("modified_at", "")) and stat.st_size == int(prior.get("file_size", 0)):
                        skipped += 1
                        continue
                    if progress:
                        progress(path.name)
                    self.index_file(path, source_kind="folder")
                    indexed += 1
                except Exception as exc:
                    failed += 1
                    failures.append(f"{path.name}: {exc}")
            if scanned > self.MAX_FOLDER_FILES or candidates > self.MAX_FOLDER_CANDIDATES:
                break
        return {
            "folder": str(root), "scanned": scanned, "indexed": indexed,
            "skipped": skipped, "failed": failed, "errors": failures[:20],
        }

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        with self._lock:
            collection = self._get_collection()
            count = collection.count()
            if count <= 0:
                return []
            embedding = self._embed([query])[0]
            try:
                result = collection.query(
                    query_embeddings=[embedding],
                    n_results=min(max(1, int(top_k)), count),
                    include=["documents", "metadatas", "distances"],
                )
            except Exception as exc:
                raise KnowledgeBaseError(f"Knowledge search failed: {exc}") from exc
        hits: list[dict[str, Any]] = []
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        for document, metadata, distance in zip(docs, metas, distances):
            if not document or not metadata:
                continue
            score = float(distance) if distance is not None else 1.0
            if score > self.MAX_DISTANCE:
                continue
            hits.append({
                "text": str(document),
                "source_name": str(metadata.get("source_name", "Unknown source")),
                "source_id": str(metadata.get("source_id", "")),
                "chunk_index": int(metadata.get("chunk_index", 0)),
                "distance": score,
            })
        return hits

    @staticmethod
    def _extract_link_terms(text: str, limit: int = 8) -> list[str]:
        """Extract conservative, exact-match anchors for bounded cross-file lookup."""
        text = str(text or "")
        candidates: list[str] = []

        # Project/reference identifiers (for example NOVA-741 or ORBIT_208).
        candidates.extend(re.findall(r"\b[A-Z][A-Z0-9]{1,}(?:[-_/][A-Z0-9]{2,})+\b", text))
        # Email addresses are highly distinctive and useful for linking records.
        candidates.extend(re.findall(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, flags=re.I))
        # Values following common English/Arabic identity and reference labels.
        label_patterns = (
            r"(?im)^\s*(?:owner|project owner|client|customer|contact|assignee|assigned to|project lead|name|"
            r"مالك المشروع|المالك|اسم العميل|اسم الشخص|الاسم|المسؤول)\s*[:：]\s*([^\r\n|,;]{3,72})",
            r"(?im)^\s*(?:project code|reference(?: id)?|ticket(?: id)?|invoice(?: number)?|"
            r"رقم المشروع|الرقم المرجعي|كود المشروع|رقم التذكرة)\s*[:：]\s*([A-Z0-9][A-Z0-9._/-]{3,})",
        )
        for pattern in label_patterns:
            candidates.extend(re.findall(pattern, text))
        # Two- or three-part English proper-name candidates.
        candidates.extend(re.findall(r"\b(?:[A-Z][a-z]{2,}\s+){1,2}[A-Z][a-z]{2,}\b", text))
        # Full dates are useful anchors; month names are intentionally explicit.
        month = (r"January|February|March|April|May|June|July|August|September|October|November|December")
        candidates.extend(re.findall(rf"\b\d{{1,2}}\s+(?:{month})\s+\d{{4}}\b", text, flags=re.I))
        candidates.extend(re.findall(rf"\b(?:{month})\s+\d{{1,2}},?\s+\d{{4}}\b", text, flags=re.I))

        generic = {
            "project owner", "project name", "project code", "development status",
            "launch date", "beta testing", "internal review", "knowledge base",
            "source document", "development team", "last updated", "created by",
        }
        output: list[str] = []
        seen: set[str] = set()
        for value in candidates:
            value = re.sub(r"\s+", " ", value).strip(" .,:;()[]{}")
            key = value.casefold()
            if len(value) < 6 or key in generic or key in seen:
                continue
            seen.add(key)
            output.append(value)
            if len(output) >= limit:
                break
        return output

    def search_with_relations(
        self,
        query: str,
        top_k: int = 6,
        max_related: int = 6,
    ) -> list[dict[str, Any]]:
        """Retrieve semantic matches, then find exact shared anchors in other sources.

        The second hop is deliberately lexical and bounded: it only reports that the same
        identifier/name/date text occurs in another indexed chunk; it does not assert that
        the two documents are otherwise factually related.
        """
        query = (query or "").strip()
        if not query:
            return []

        direct_hits = self.search(query, top_k=top_k)
        results: list[dict[str, Any]] = []
        seen_chunks: set[tuple[str, int]] = set()
        for hit in direct_hits:
            item = dict(hit)
            item["match_kind"] = "semantic"
            item["relationship"] = ""
            results.append(item)
            seen_chunks.add((item.get("source_id", ""), int(item.get("chunk_index", 0))))

        # Query anchors allow a question that names two records to retrieve both sides,
        # even when the first semantic pass strongly favors only one of them.
        term_sources: list[tuple[str, str]] = [(term, "the user's question") for term in self._extract_link_terms(query, limit=6)]
        for hit in direct_hits:
            for term in self._extract_link_terms(hit.get("text", ""), limit=8):
                term_sources.append((term, str(hit.get("source_name", "a retrieved source"))))

        unique_terms: list[tuple[str, str]] = []
        used_terms: set[str] = set()
        for term, source_name in term_sources:
            key = term.casefold()
            if key not in used_terms:
                used_terms.add(key)
                unique_terms.append((term, source_name))
            if len(unique_terms) >= 10:
                break

        if not unique_terms or max_related <= 0:
            return results

        related_added = 0
        source_counts: dict[str, int] = {}
        with self._lock:
            collection = self._get_collection()
            for term, linked_from in unique_terms:
                if related_added >= max_related:
                    break
                try:
                    matches = collection.get(
                        where_document={"$contains": term},
                        include=["documents", "metadatas"],
                        limit=30,
                    )
                except Exception:
                    # Keep semantic retrieval available if a Chroma build does not support
                    # document substring filters or an individual lookup fails.
                    continue

                documents = matches.get("documents") or []
                metadatas = matches.get("metadatas") or []
                for document, metadata in zip(documents, metadatas):
                    if related_added >= max_related:
                        break
                    if not document or not metadata:
                        continue
                    source_id = str(metadata.get("source_id", ""))
                    chunk_index = int(metadata.get("chunk_index", 0) or 0)
                    identity = (source_id, chunk_index)
                    if not source_id or identity in seen_chunks:
                        continue
                    source_name = str(metadata.get("source_name", "Unknown source"))
                    if source_counts.get(source_id, 0) >= 2:
                        continue
                    # Chroma's contains filter is the primary lookup; this final exact
                    # verification prevents a fuzzy/normalised match being described as exact.
                    if term.casefold() not in str(document).casefold():
                        continue
                    results.append({
                        "text": str(document),
                        "source_name": source_name,
                        "source_id": source_id,
                        "chunk_index": chunk_index,
                        "distance": None,
                        "match_kind": "shared_reference",
                        "relationship": term,
                        "linked_from": linked_from,
                    })
                    seen_chunks.add(identity)
                    source_counts[source_id] = source_counts.get(source_id, 0) + 1
                    related_added += 1

        return results

    def list_sources(self) -> list[dict[str, Any]]:
        with self._lock:
            collection = self._get_collection()
            try:
                raw = collection.get(include=["metadatas"])
            except Exception as exc:
                raise KnowledgeBaseError(f"Could not list knowledge sources: {exc}") from exc
        grouped: dict[str, dict[str, Any]] = {}
        for metadata in raw.get("metadatas") or []:
            if not metadata:
                continue
            source_id = str(metadata.get("source_id", ""))
            if not source_id:
                continue
            item = grouped.setdefault(source_id, {
                "source_id": source_id,
                "name": str(metadata.get("source_name", "Unknown source")),
                "path": str(metadata.get("source_path", "")),
                "indexed_at": str(metadata.get("indexed_at", "")),
                "chunks": 0,
                "modified_at": str(metadata.get("modified_at", "")),
                "file_size": int(metadata.get("file_size", 0) or 0),
                "source_kind": str(metadata.get("source_kind", "file")),
            })
            item["chunks"] += 1
        return sorted(grouped.values(), key=lambda item: item.get("indexed_at", ""), reverse=True)

    def delete_source(self, source_id: str) -> None:
        source_id = str(source_id or "").strip()
        if not source_id:
            raise KnowledgeBaseError("Select a source first.")
        with self._lock:
            collection = self._get_collection()
            try:
                collection.delete(where={"source_id": source_id})
            except Exception as exc:
                raise KnowledgeBaseError(f"Could not remove this source: {exc}") from exc
