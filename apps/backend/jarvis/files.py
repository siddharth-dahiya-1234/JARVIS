from pathlib import Path


class FileScopeError(PermissionError):
    pass


class WorkspaceFileService:
    """Read-only file access constrained to the configured workspace root."""

    def __init__(self, root: Path, max_read_bytes: int = 2_000_000):
        self.root = root.resolve()
        self.max_read_bytes = max_read_bytes
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        if not candidate.is_relative_to(self.root):
            raise FileScopeError("Path is outside the JARVIS workspace.")
        return candidate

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
        if path.stat().st_size > self.max_read_bytes:
            raise ValueError("File exceeds the configured text-read size limit.")
        return path.read_text(encoding="utf-8")
