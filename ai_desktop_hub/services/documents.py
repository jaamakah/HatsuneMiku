from __future__ import annotations

import base64
import csv
import html
import io
import json
import re
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 24 * 1024 * 1024
MAX_TEXT_CHARS = 10_000
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".rst", ".log", ".ini", ".cfg", ".toml",
    ".yaml", ".yml", ".json", ".csv", ".tsv", ".py", ".js", ".ts", ".tsx",
    ".jsx", ".html", ".htm", ".css", ".xml", ".sql", ".sh", ".bat", ".ps1",
    ".java", ".cs", ".cpp", ".c", ".h", ".hpp", ".go", ".rs", ".php",
    ".dart", ".kt", ".swift", ".ipynb", ".env.example", ".gitignore",
}


class DocumentReadError(RuntimeError):
    pass


def _read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "cp1256", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    raise DocumentReadError("This text file's encoding is not supported.")


def _html_to_text(source: str) -> str:
    source = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", source)
    source = re.sub(r"(?i)</(p|div|li|tr|h[1-6]|br|section|article)>", "\n", source)
    source = re.sub(r"(?s)<[^>]+>", " ", source)
    source = html.unescape(source)
    return re.sub(r"[ \t\u00a0]+", " ", re.sub(r"\n\s*\n+", "\n\n", source)).strip()


def _extract_pdf(path: Path, max_chars: int = MAX_TEXT_CHARS) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise DocumentReadError("PDF reading needs pypdf. Run the install command in INSTALL_FEATURES_AR.txt.") from exc
    try:
        reader = PdfReader(str(path))
        chunks = []
        for index, page in enumerate(reader.pages[:80]):
            text = page.extract_text() or ""
            if text.strip():
                chunks.append(f"[Page {index + 1}]\n{text}")
            if sum(len(part) for part in chunks) > max_chars:
                break
        return "\n\n".join(chunks)
    except Exception as exc:
        raise DocumentReadError(f"Could not read this PDF: {exc}") from exc


def _extract_docx(path: Path, max_chars: int = MAX_TEXT_CHARS) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise DocumentReadError("Word document reading needs python-docx. Run the install command in INSTALL_FEATURES_AR.txt.") from exc
    try:
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table_index, table in enumerate(doc.tables, start=1):
            parts.append(f"[Table {table_index}]")
            for row in table.rows:
                parts.append(" | ".join(cell.text.replace("\n", " / ").strip() for cell in row.cells))
        return "\n".join(parts)[:max_chars]
    except Exception as exc:
        raise DocumentReadError(f"Could not read this Word document: {exc}") from exc


def _extract_xlsx(path: Path, max_chars: int = MAX_TEXT_CHARS) -> str:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise DocumentReadError("Excel reading needs openpyxl. Run the install command in INSTALL_FEATURES_AR.txt.") from exc
    try:
        workbook = load_workbook(str(path), read_only=True, data_only=True)
        parts = []
        chars = 0
        for sheet in workbook.worksheets[:12]:
            parts.append(f"[Sheet: {sheet.title}]")
            for row in sheet.iter_rows(values_only=True):
                values = ["" if value is None else str(value) for value in row]
                line = " | ".join(values).rstrip(" |")
                if line.strip():
                    parts.append(line)
                    chars += len(line)
                if chars >= max_chars:
                    break
            if chars >= max_chars:
                break
        workbook.close()
        return "\n".join(parts)
    except Exception as exc:
        raise DocumentReadError(f"Could not read this Excel file: {exc}") from exc


def _extract_pptx(path: Path, max_chars: int = MAX_TEXT_CHARS) -> str:
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise DocumentReadError("PowerPoint reading needs python-pptx. Run the install command in INSTALL_FEATURES_AR.txt.") from exc
    try:
        presentation = Presentation(str(path))
        parts = []
        for slide_index, slide in enumerate(presentation.slides[:80], start=1):
            lines = []
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False):
                    text = shape.text.strip()
                    if text:
                        lines.append(text)
                if getattr(shape, "has_table", False):
                    for row in shape.table.rows:
                        lines.append(" | ".join(cell.text.strip() for cell in row.cells))
            if lines:
                parts.append(f"[Slide {slide_index}]\n" + "\n".join(lines))
            if sum(len(part) for part in parts) > max_chars:
                break
        return "\n\n".join(parts)
    except Exception as exc:
        raise DocumentReadError(f"Could not read this PowerPoint file: {exc}") from exc


def read_attachment(path_like: str | Path, max_text_chars: int = MAX_TEXT_CHARS) -> dict[str, Any]:
    """Extract text or image bytes from a user-selected attachment without executing it."""
    path = Path(path_like).expanduser().resolve()
    if not path.is_file():
        raise DocumentReadError("The selected file no longer exists.")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise DocumentReadError(f"Could not inspect the file: {exc}") from exc
    if size > MAX_FILE_BYTES:
        raise DocumentReadError("This file is larger than 24 MB. Please choose a smaller file or split it into parts.")
    ext = path.suffix.lower()
    result: dict[str, Any] = {"name": path.name, "path": str(path), "text": "", "images": [], "note": ""}

    if ext in IMAGE_EXTENSIONS:
        if size > 12 * 1024 * 1024:
            raise DocumentReadError("Images above 12 MB are not attached directly. Please resize the image first.")
        result["images"] = [base64.b64encode(path.read_bytes()).decode("ascii")]
        result["text"] = f"The user attached an image named {path.name}. Inspect it and answer the user's request."
        return result
    if ext == ".pdf":
        text = _extract_pdf(path, max_text_chars)
    elif ext == ".docx":
        text = _extract_docx(path, max_text_chars)
    elif ext == ".xlsx":
        text = _extract_xlsx(path, max_text_chars)
    elif ext == ".pptx":
        text = _extract_pptx(path, max_text_chars)
    elif ext in TEXT_EXTENSIONS or path.name.lower() in {"readme", "license", "makefile", "dockerfile"}:
        text = _read_text_file(path)
        if ext in {".html", ".htm"}:
            text = _html_to_text(text)
        elif ext == ".ipynb":
            try:
                notebook = json.loads(text)
                snippets = []
                for cell in notebook.get("cells", []):
                    cell_text = "".join(cell.get("source", []))
                    if cell_text.strip():
                        snippets.append(f"[{cell.get('cell_type', 'cell')}]\n{cell_text}")
                text = "\n\n".join(snippets)
            except Exception:
                pass
        elif ext == ".csv":
            # Normalize CSV to readable rows, preserving columns for the model.
            try:
                rows = list(csv.reader(io.StringIO(text)))
                text = "\n".join(" | ".join(cell for cell in row) for row in rows)
            except Exception:
                pass
        elif ext == ".rtf":
            text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", text)
            text = re.sub(r"\\[a-zA-Z]+-?\d* ?|[{}]", " ", text)
    elif ext == ".rtf":
        text = _read_text_file(path)
        text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", text)
        text = re.sub(r"\\[a-zA-Z]+-?\d* ?|[{}]", " ", text)
    else:
        raise DocumentReadError(
            f"This file type ({ext or 'unknown'}) isn't supported for text extraction yet. Supported files include PDF, DOCX, PPTX, XLSX, TXT, code files, CSV, JSON, and images."
        )

    text = (text or "").replace("\x00", "").strip()
    if not text:
        raise DocumentReadError("No selectable text was found. This may be a scanned PDF; a local OCR engine is needed to read it.")
    if len(text) > max_text_chars:
        text = text[:max_text_chars].rstrip()
        result["note"] = f"Only the first {max_text_chars:,} characters were extracted."
    result["text"] = text
    return result
