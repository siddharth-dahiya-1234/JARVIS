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


def test_workspace_content_search_returns_bounded_snippets(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "project.md").write_text(
        "# Project\nJARVIS voice pipeline is ready.\nSecond line.", encoding="utf-8"
    )
    (tmp_path / "binary.bin").write_bytes(b"\\x00\\xff\\x00")
    matches = service.search_content("voice pipeline")
    assert len(matches) == 1
    assert matches[0]["path"] == "project.md"
    assert matches[0]["line"] == 2
    assert matches[0]["snippet"] == "JARVIS voice pipeline is ready."


def test_workspace_content_search_skips_oversized_and_unsupported_files(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "large.txt").write_text("secret phrase", encoding="utf-8")
    (tmp_path / "data.csv").write_text("secret phrase", encoding="utf-8")
    matches = service.search_content("secret phrase", max_file_bytes=5)
    assert matches == []


def test_workspace_content_search_respects_match_limit(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "many.txt").write_text(
        "\\n".join(["needle"] * 20), encoding="utf-8"
    )
    matches = service.search_content("needle", limit=3)
    assert len(matches) == 3
