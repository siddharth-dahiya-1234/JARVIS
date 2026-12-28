from pathlib import Path

import pytest

from jarvis.files import FileScopeError, WorkspaceFileService


def test_workspace_lists_searches_and_reads(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "notes.txt").write_text("JARVIS project notes", encoding="utf-8")
    assert service.search("notes")[0]["name"] == "notes.txt"
    assert service.read_text("notes.txt") == "JARVIS project notes"


def test_workspace_rejects_path_escape(tmp_path: Path):
    service = WorkspaceFileService(tmp_path / "workspace")
    with pytest.raises(FileScopeError):
        service.read_text("../outside.txt")


def test_workspace_enforces_read_size_limit(tmp_path: Path):
    service = WorkspaceFileService(tmp_path, max_read_bytes=4)
    (tmp_path / "large.txt").write_text("12345", encoding="utf-8")
    with pytest.raises(ValueError):
        service.read_text("large.txt")
