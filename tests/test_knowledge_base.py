from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_desktop_hub.services.knowledge_base import KnowledgeBaseService


class KnowledgeBaseUtilityTests(unittest.TestCase):
    def test_chunk_text_preserves_all_content(self):
        text = ("A paragraph about Tsuki and local AI.\n\n" * 180).strip()
        chunks = KnowledgeBaseService.chunk_text(text)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(0 < len(chunk) <= KnowledgeBaseService.CHUNK_SIZE for chunk in chunks))
        self.assertIn("local AI", " ".join(chunks))

    def test_chunk_text_empty_input(self):
        self.assertEqual(KnowledgeBaseService.chunk_text("  \n\t"), [])

    def test_source_id_is_stable_and_path_specific(self):
        with tempfile.TemporaryDirectory() as folder:
            first = Path(folder) / "one.txt"
            second = Path(folder) / "two.txt"
            self.assertEqual(
                KnowledgeBaseService.source_id_for(first),
                KnowledgeBaseService.source_id_for(first),
            )
            self.assertNotEqual(
                KnowledgeBaseService.source_id_for(first),
                KnowledgeBaseService.source_id_for(second),
            )

    def test_folder_indexing_rejects_hidden_and_sensitive_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            safe = root / "notes.txt"
            hidden = root / ".env"
            secret = root / "client_passwords.txt"
            ignored = root / ".git" / "config.txt"
            safe.write_text("safe", encoding="utf-8")
            hidden.write_text("secret", encoding="utf-8")
            secret.write_text("secret", encoding="utf-8")
            ignored.parent.mkdir()
            ignored.write_text("git", encoding="utf-8")
            self.assertTrue(KnowledgeBaseService.is_safe_folder_file(safe))
            self.assertFalse(KnowledgeBaseService.is_safe_folder_file(hidden))
            self.assertFalse(KnowledgeBaseService.is_safe_folder_file(secret))
            self.assertFalse(KnowledgeBaseService.is_safe_folder_file(ignored))

    def test_folder_sync_indexes_supported_files_and_skips_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "one.txt").write_text("A local Tsuki reference.", encoding="utf-8")
            (root / "image.png").write_bytes(b"not indexed")
            service = KnowledgeBaseService(root / "index")
            with patch.object(service, "list_sources", return_value=[]), \
                 patch.object(service, "index_file", return_value={"name": "one.txt"}) as index:
                result = service.sync_folder(root)
                self.assertEqual(result["indexed"], 1)
                self.assertEqual(result["skipped"], 1)
                index.assert_called_once()
            indexed_path = str((root / "one.txt").resolve())
            stat = (root / "one.txt").stat()
            existing = [{
                "path": indexed_path,
                "modified_at": str(stat.st_mtime),
                "file_size": stat.st_size,
            }]
            with patch.object(service, "list_sources", return_value=existing), \
                 patch.object(service, "index_file") as index:
                result = service.sync_folder(root)
                self.assertEqual(result["indexed"], 0)
                self.assertGreaterEqual(result["skipped"], 2)
                index.assert_not_called()

    def test_index_list_search_and_delete_flow_with_fake_chroma(self):
        class FakeCollection:
            def __init__(self):
                self.rows = {}
            def delete(self, where):
                source_id = where["source_id"]
                self.rows = {key: value for key, value in self.rows.items() if value["metadata"]["source_id"] != source_id}
            def upsert(self, ids, documents, embeddings, metadatas):
                for key, doc, embedding, metadata in zip(ids, documents, embeddings, metadatas):
                    self.rows[key] = {"document": doc, "embedding": embedding, "metadata": metadata}
            def count(self):
                return len(self.rows)
            def query(self, query_embeddings, n_results, include):
                values = list(self.rows.values())[:n_results]
                return {
                    "documents": [[item["document"] for item in values]],
                    "metadatas": [[item["metadata"] for item in values]],
                    "distances": [[0.1 for _ in values]],
                }
            def get(self, where=None, include=None):
                values = list(self.rows.items())
                if where:
                    values = [(key, value) for key, value in values if value["metadata"].get("source_id") == where.get("source_id")]
                return {"ids": [key for key, _ in values], "metadatas": [value["metadata"] for _, value in values]}
        fake_collection = FakeCollection()
        class FakePersistentClient:
            def __init__(self, path, settings=None):
                self.path = path
                self.settings = settings
            def get_or_create_collection(self, name, metadata):
                return fake_collection
        fake_chromadb = types.ModuleType("chromadb")
        fake_chromadb.PersistentClient = FakePersistentClient
        fake_chromadb.config = types.SimpleNamespace(Settings=lambda **kwargs: kwargs)
        fake_config = types.ModuleType("chromadb.config")
        fake_config.Settings = lambda **kwargs: kwargs
        with tempfile.TemporaryDirectory() as folder:
            source_path = Path(folder) / "reference.txt"
            source_path.write_text("A local reference source", encoding="utf-8")
            service = KnowledgeBaseService(Path(folder) / "index")
            with patch.dict(sys.modules, {"chromadb": fake_chromadb, "chromadb.config": fake_config}), \
                 patch.object(service, "_embed", side_effect=lambda texts: [[0.1, 0.2] for _ in texts]), \
                 patch("ai_desktop_hub.services.knowledge_base.read_attachment", return_value={"text": "Tsuki uses a local reference library."}):
                indexed = service.index_file(source_path)
                self.assertEqual(indexed["name"], "reference.txt")
                self.assertEqual(len(service.list_sources()), 1)
                hits = service.search("What does Tsuki use?")
                self.assertTrue(hits)
                self.assertEqual(hits[0]["source_name"], "reference.txt")
                service.delete_source(indexed["source_id"])
                self.assertEqual(service.list_sources(), [])


if __name__ == "__main__":
    unittest.main()
