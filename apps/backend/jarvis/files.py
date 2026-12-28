import hashlib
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
