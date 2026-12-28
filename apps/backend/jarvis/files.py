import csv
import hashlib
import io
import zipfile
import xml.etree.ElementTree as ET
import math
import os
from collections import Counter, defaultdict
from pathlib import Path, PureWindowsPath


class FileScopeError(PermissionError):
    pass


class WorkspaceFileService:
    """Read-only file access constrained to the configured workspace root."""

    def __init__(self, root: Path, max_read_bytes: int = 2_000_000):
        self.root = root.resolve()
        self.max_read_bytes = max_read_bytes
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, relative_path: str) -> Path:
        # Treat both slash styles as separators so Windows paths cannot smuggle
        # traversal components through a backend running on another platform.
        normalized = relative_path.replace("\\", "/")
        requested = Path(normalized)
        windows_requested = PureWindowsPath(relative_path)
        if (
            requested.is_absolute()
            or requested.drive
            or windows_requested.is_absolute()
            or windows_requested.drive
            or any(part in {"", ".", ".."} for part in requested.parts)
        ):
            raise FileScopeError("Path must be a relative path inside the JARVIS workspace.")

        candidate = self.root
        for part in requested.parts:
            candidate = candidate / part
            if candidate.is_symlink():
                raise FileScopeError("Symbolic links are not accessible through the workspace API.")

        resolved = candidate.resolve()
        if not resolved.is_relative_to(self.root):
            raise FileScopeError("Path is outside the JARVIS workspace.")
        return resolved

    def list_files(self, limit: int = 200) -> list[dict]:
        results = []
        for path in self.root.rglob("*"):
            if len(results) >= limit:
                break
            try:
                resolved = path.resolve()
                if not resolved.is_relative_to(self.root) or path.is_symlink():
                    continue
                if path.is_file():
                    stat = path.stat()
                    results.append({
                        "path": path.relative_to(self.root).as_posix(),
                        "name": path.name,
                        "suffix": path.suffix.lower(),
                        "size": stat.st_size,
                        "modified_at": stat.st_mtime,
                    })
            except (OSError, RuntimeError):
                continue
        return results

    def search(self, query: str, limit: int = 50) -> list[dict]:
        needle = query.casefold()
        return [
            item for item in self.list_files(limit=1000)
            if needle in item["name"].casefold() or needle in item["path"].casefold()
        ][:limit]

    def read_text(self, relative_path: str) -> str:
        path = self._resolve(relative_path)
        if not path.is_file():
            raise FileNotFoundError("File not found.")
        # Read at most limit + 1 bytes. A stat-then-read check alone is racy:
        # another process could grow the file after stat() and exhaust memory.
        with path.open("rb") as source:
            payload = source.read(self.max_read_bytes + 1)
        if len(payload) > self.max_read_bytes:
            raise ValueError("File exceeds the configured text-read size limit.")
        return payload.decode("utf-8")

    def search_content(
        self,
        query: str,
        limit: int = 50,
        max_files: int = 500,
        max_file_bytes: int = 1_000_000,
        max_total_bytes: int = 20_000_000,
    ) -> list[dict]:
        """Search a bounded set of UTF-8 text files without returning full file contents."""
        needle = query.strip().casefold()
        if not needle:
            return []
        text_suffixes = {
            ".txt", ".md", ".rst", ".py", ".js", ".jsx", ".ts", ".tsx",
            ".json", ".csv", ".html", ".htm", ".css", ".sql", ".yaml",
            ".yml", ".toml", ".ini", ".cfg", ".log", ".xml", ".sh", ".ps1",
        }
        if limit < 1 or max_files < 1 or max_file_bytes < 1 or max_total_bytes < 1:
            raise ValueError("Workspace search limits must be positive integers.")

        matches = []
        scanned_bytes = 0
        for item in self.list_files(limit=max_files):
            if len(matches) >= limit or scanned_bytes >= max_total_bytes:
                break
            if item["suffix"] not in text_suffixes or item["size"] > max_file_bytes:
                continue
            try:
                path = self._resolve(item["path"])
                if not path.is_file():
                    continue
                remaining = max_total_bytes - scanned_bytes
                read_limit = min(max_file_bytes, remaining)
                with path.open("rb") as source:
                    payload = source.read(read_limit + 1)
                if len(payload) > read_limit:
                    if remaining <= max_file_bytes:
                        break
                    continue
                scanned_bytes += len(payload)
                content = payload.decode("utf-8")
            except (OSError, RuntimeError, UnicodeDecodeError, FileScopeError):
                continue
            for line_number, line in enumerate(content.splitlines(), start=1):
                if needle in line.casefold():
                    matches.append({
                        "path": item["path"],
                        "name": item["name"],
                        "line": line_number,
                        "snippet": line.strip()[:300],
                        "modified_at": item["modified_at"],
                    })
                    if len(matches) >= limit:
                        break
        return matches




    def create_text(self, relative_path: str, content: str) -> dict:
        """Create a new bounded text/code file in the workspace; never overwrite."""
        if not isinstance(content, str) or not content or len(content.encode("utf-8")) > 100_000:
            raise ValueError("New file content must be non-empty and no larger than 100 KB.")
        if "\x00" in content:
            raise ValueError("Null bytes are not allowed in text files.")
        path = self._resolve(relative_path)
        allowed_suffixes = {
            ".txt", ".md", ".rst", ".py", ".json", ".yaml", ".yml", ".toml",
            ".ini", ".cfg", ".csv", ".ts", ".tsx", ".js", ".jsx", ".css",
            ".html", ".xml", ".sql", ".rs", ".go", ".java", ".c", ".h",
            ".cpp", ".sh", ".ps1",
        }
        if path.suffix.lower() not in allowed_suffixes:
            raise ValueError("File extension is not enabled for workspace text creation.")
        if not path.parent.is_dir():
            raise ValueError("Parent directory must already exist inside the workspace.")
        payload = content.encode("utf-8")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        try:
            descriptor = os.open(path, flags, 0o600)
        except FileExistsError as exc:
            raise ValueError("Refusing to overwrite an existing workspace file.") from exc
        try:
            with os.fdopen(descriptor, "wb") as target:
                target.write(payload)
                target.flush()
                os.fsync(target.fileno())
            actual = path.read_bytes()
            verified = hashlib.sha256(actual).hexdigest() == hashlib.sha256(payload).hexdigest()
            if not verified:
                raise RuntimeError("New workspace file failed its content verification.")
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {
            "created": True,
            "verified": verified,
            "path": relative_path,
            "bytes_written": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }

    def read_document(self, relative_path: str, max_characters: int = 50000) -> dict:
        """Extract bounded text from common text files and DOCX without executing content."""
        if not 1000 <= max_characters <= 100000:
            raise ValueError("Document text limit must be between 1000 and 100000 characters.")
        path = self._resolve(relative_path)
        if not path.is_file():
            raise FileNotFoundError("Document not found.")
        suffix = path.suffix.lower()
        supported_text = {".txt", ".md", ".rst", ".csv", ".json", ".yaml", ".yml", ".xml"}
        if suffix not in supported_text | {".docx", ".pdf"}:
            raise ValueError("Supported document formats are TXT, Markdown, CSV, JSON, YAML, XML, DOCX and PDF.")
        with path.open("rb") as source:
            payload = source.read(5_000_001)
        if len(payload) > 5_000_000:
            raise ValueError("Document exceeds the 5 MB extraction limit.")
        page_count = None
        if suffix == ".pdf":
            extracted, page_count = self._extract_pdf(payload)
            document_format = "pdf"
        elif suffix == ".docx":
            try:
                with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                    entries = archive.infolist()
                    if len(entries) > 2000 or sum(item.file_size for item in entries) > 10_000_000:
                        raise ValueError("DOCX archive exceeds the safe extraction limits.")
                    document = archive.getinfo("word/document.xml")
                    if document.file_size > 2_000_000:
                        raise ValueError("DOCX document XML exceeds the safe extraction limit.")
                    xml_payload = archive.read(document)
                if b"<!DOCTYPE" in xml_payload.upper() or b"<!ENTITY" in xml_payload.upper():
                    raise ValueError("DOCX document contains a prohibited XML declaration.")
                root = ET.fromstring(xml_payload)
                namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                paragraphs = []
                for paragraph in root.findall(".//w:p", namespace):
                    text = "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
                    if text.strip():
                        paragraphs.append(text)
                extracted = "\n".join(paragraphs)
                document_format = "docx"
            except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
                raise ValueError("DOCX file is invalid or could not be parsed.") from exc
        else:
            try:
                extracted = payload.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise ValueError("Document is not valid UTF-8 text.") from exc
            document_format = suffix.lstrip(".")
        return {
            "path": relative_path,
            "format": document_format,
            "page_count": page_count,
            "text": extracted[:max_characters],
            "character_count": len(extracted),
            "truncated": len(extracted) > max_characters,
            "read_only": True,
        }


    @staticmethod
    def _extract_pdf(payload: bytes) -> tuple[str, int]:
        """Extract bounded PDF text without executing embedded content."""
        if not payload.startswith(b"%PDF-"):
            raise ValueError("PDF file does not have a valid PDF header.")
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError(
                "PDF extraction is not installed. Run `uv sync --project apps/backend --extra pdf`."
            ) from exc
        try:
            reader = PdfReader(io.BytesIO(payload), strict=True)
            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported; provide an unlocked copy.")
            page_count = len(reader.pages)
            if page_count > 250:
                raise ValueError("PDF exceeds the 250-page extraction limit.")
            extracted_pages = []
            total_characters = 0
            for index, page in enumerate(reader.pages):
                page_text = page.extract_text(extraction_mode="plain") or ""
                total_characters += len(page_text)
                if total_characters > 2_000_000:
                    raise ValueError("PDF extracted text exceeds the 2 MB character limit.")
                if page_text.strip():
                    extracted_pages.append(f"[Page {index + 1}]\\n{page_text.strip()}")
            return "\\n\\n".join(extracted_pages), page_count
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("PDF is malformed or its text could not be extracted safely.") from exc

    def analyze_csv(self, relative_path: str, max_rows: int = 10000) -> dict:
        """Analyze a bounded CSV without executing formulas or modifying the source."""
        if not 1 <= max_rows <= 10000:
            raise ValueError("CSV analysis row limit must be between 1 and 10000.")
        path = self._resolve(relative_path)
        if path.suffix.lower() != ".csv":
            raise ValueError("Only .csv files can be analyzed by this tool.")
        if not path.is_file():
            raise FileNotFoundError("CSV file not found.")
        with path.open("rb") as source:
            payload = source.read(min(self.max_read_bytes, 2_000_000) + 1)
        if len(payload) > min(self.max_read_bytes, 2_000_000):
            raise ValueError("CSV exceeds the 2 MB analysis size limit.")
        try:
            reader = csv.reader(io.StringIO(payload.decode("utf-8-sig"), newline=""))
            headers = next(reader, None)
            if not headers:
                raise ValueError("CSV file is empty or has no header row.")
            if len(headers) > 100:
                raise ValueError("CSV files are limited to 100 columns.")
            names = []
            seen = {}
            for index, raw in enumerate(headers):
                base = (raw.strip() or f"column_{index + 1}")[:120]
                seen[base] = seen.get(base, 0) + 1
                names.append(base if seen[base] == 1 else f"{base}_{seen[base]}")
            values = [[] for _ in names]
            preview = []
            scanned_rows = 0
            truncated = False
            for row in reader:
                if not row or all(not cell.strip() for cell in row):
                    continue
                if scanned_rows >= max_rows:
                    truncated = True
                    break
                row = (row + [""] * len(names))[:len(names)]
                scanned_rows += 1
                for index, cell in enumerate(row):
                    values[index].append(cell.strip()[:2000])
                if len(preview) < 10:
                    preview.append(dict(zip(names, row, strict=False)))
        except (csv.Error, UnicodeDecodeError) as exc:
            raise ValueError("CSV could not be parsed as valid UTF-8 comma-separated data.") from exc

        columns = []
        for name, cells in zip(names, values, strict=True):
            nonempty = [cell for cell in cells if cell]
            numeric = []
            for cell in nonempty:
                try:
                    number = float(cell.replace(",", ""))
                    if math.isfinite(number):
                        numeric.append(number)
                except ValueError:
                    continue
            missing = len(cells) - len(nonempty)
            if nonempty and len(numeric) >= max(1, math.ceil(len(nonempty) * 0.8)):
                columns.append({
                    "name": name, "kind": "numeric", "non_empty": len(nonempty),
                    "missing": missing, "numeric_count": len(numeric),
                    "min": min(numeric), "max": max(numeric),
                    "mean": math.fsum(numeric) / len(numeric),
                })
            else:
                counts = Counter(nonempty)
                columns.append({
                    "name": name, "kind": "categorical", "non_empty": len(nonempty),
                    "missing": missing,
                    "unique": len(counts),
                    "top_values": [
                        {"value": value[:120], "count": count}
                        for value, count in counts.most_common(10)
                    ],
                })
        return {
            "path": relative_path,
            "row_count": scanned_rows,
            "column_count": len(names),
            "truncated": truncated,
            "columns": columns,
            "preview": preview,
            "read_only": True,
            "limits": {"max_rows": max_rows, "max_bytes": min(self.max_read_bytes, 2_000_000), "max_columns": 100},
        }

    def analyze_storage(
        self,
        max_files: int = 5000,
        max_hash_bytes: int = 100_000_000,
        largest_limit: int = 20,
    ) -> dict:
        """Return a bounded workspace inventory and exact-duplicate report.

        Only same-size candidates are hashed. Hashing is capped by a total byte
        budget, reads are chunked, and files that change during hashing are
        excluded. This method never modifies workspace contents.
        """
        if max_files < 1 or max_hash_bytes < 1 or largest_limit < 1:
            raise ValueError("Storage analysis limits must be positive integers.")

        inventory = self.list_files(limit=max_files)
        extensions = Counter(item["suffix"] or "[no extension]" for item in inventory)
        total_bytes = sum(item["size"] for item in inventory)
        largest = sorted(inventory, key=lambda item: item["size"], reverse=True)[:largest_limit]

        candidates: dict[int, list[dict]] = defaultdict(list)
        for item in inventory:
            if item["size"] > 0:
                candidates[item["size"]].append(item)

        digest_groups: dict[str, list[dict]] = defaultdict(list)
        hashed_bytes = 0
        skipped_candidates = 0
        for size, items in sorted(candidates.items()):
            if len(items) < 2:
                continue
            for item in items:
                if hashed_bytes + size > max_hash_bytes:
                    skipped_candidates += 1
                    continue
                try:
                    path = self._resolve(item["path"])
                    before = path.stat()
                    if not path.is_file() or before.st_size != size:
                        skipped_candidates += 1
                        continue
                    digest = hashlib.sha256()
                    bytes_read = 0
                    with path.open("rb") as source:
                        while chunk := source.read(1024 * 1024):
                            bytes_read += len(chunk)
                            if bytes_read > size:
                                break
                            digest.update(chunk)
                    after = path.stat()
                    if (
                        bytes_read != size
                        or before.st_size != after.st_size
                        or before.st_mtime_ns != after.st_mtime_ns
                    ):
                        skipped_candidates += 1
                        continue
                    hashed_bytes += bytes_read
                    digest_groups[digest.hexdigest()].append(item)
                except (OSError, RuntimeError, FileScopeError):
                    skipped_candidates += 1

        duplicates = []
        for digest, items in digest_groups.items():
            if len(items) < 2:
                continue
            duplicates.append({
                "sha256": digest,
                "size": items[0]["size"],
                "copies": len(items),
                "reclaimable_bytes": items[0]["size"] * (len(items) - 1),
                "files": [item["path"] for item in items],
            })
        duplicates.sort(key=lambda group: group["reclaimable_bytes"], reverse=True)

        return {
            "scanned_files": len(inventory),
            "total_bytes": total_bytes,
            "by_extension": [
                {"extension": extension, "count": count}
                for extension, count in extensions.most_common()
            ],
            "largest_files": largest,
            "duplicate_groups": duplicates,
            "duplicate_file_count": sum(group["copies"] for group in duplicates),
            "reclaimable_bytes": sum(group["reclaimable_bytes"] for group in duplicates),
            "hashed_bytes": hashed_bytes,
            "skipped_duplicate_candidates": skipped_candidates,
            "limits": {
                "max_files": max_files,
                "max_hash_bytes": max_hash_bytes,
                "largest_limit": largest_limit,
            },
            "read_only": True,
        }
