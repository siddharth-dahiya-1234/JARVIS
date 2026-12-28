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
        "\n".join(["needle"] * 20), encoding="utf-8"
    )
    matches = service.search_content("needle", limit=3)
    assert len(matches) == 3


def test_workspace_rejects_windows_style_path_traversal(tmp_path: Path):
    service = WorkspaceFileService(tmp_path / "workspace")
    with pytest.raises(FileScopeError):
        service.read_text(r"..\\outside.txt")


def test_workspace_rejects_windows_drive_paths_on_non_windows_hosts(tmp_path: Path):
    service = WorkspaceFileService(tmp_path / "workspace")
    with pytest.raises(FileScopeError):
        service.read_text(r"C:\\Windows\\win.ini")


def test_workspace_rejects_symlink_access(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("outside secret", encoding="utf-8")
    link = root / "linked.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not available in this test environment.")
    service = WorkspaceFileService(root)
    with pytest.raises(FileScopeError):
        service.read_text("linked.txt")


def test_workspace_content_search_enforces_total_byte_budget(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "first.txt").write_text("needle and more content", encoding="utf-8")
    (tmp_path / "second.txt").write_text("needle again", encoding="utf-8")
    matches = service.search_content("needle", max_file_bytes=100, max_total_bytes=5)
    assert matches == []


def test_workspace_content_search_rejects_non_positive_limits(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    with pytest.raises(ValueError):
        service.search_content("needle", max_total_bytes=0)

def test_storage_analysis_reports_exact_duplicates_and_reclaimable_bytes(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "one.txt").write_bytes(b"same payload")
    (tmp_path / "two.bin").write_bytes(b"same payload")
    (tmp_path / "different.txt").write_bytes(b"other payload")

    report = service.analyze_storage()

    assert report["scanned_files"] == 3
    assert report["total_bytes"] == len(b"same payload") * 2 + len(b"other payload")
    assert report["duplicate_file_count"] == 2
    assert report["reclaimable_bytes"] == len(b"same payload")
    assert report["duplicate_groups"][0]["files"] == ["one.txt", "two.bin"]
    assert report["read_only"] is True
    assert (tmp_path / "one.txt").read_bytes() == b"same payload"


def test_storage_analysis_respects_hash_budget(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "one.bin").write_bytes(b"123456")
    (tmp_path / "two.bin").write_bytes(b"123456")

    report = service.analyze_storage(max_hash_bytes=5)

    assert report["duplicate_groups"] == []
    assert report["hashed_bytes"] == 0
    assert report["skipped_duplicate_candidates"] == 2


def test_storage_analysis_rejects_invalid_limits(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    with pytest.raises(ValueError):
        service.analyze_storage(max_files=0)



def test_workspace_csv_analysis_summarizes_numeric_and_categorical_columns(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    source = tmp_path / "sales.csv"
    source.write_text(
        "revenue,region\n10,North\n20,South\n30,North\n,South\n",
        encoding="utf-8",
    )
    report = service.analyze_csv("sales.csv")
    assert report["row_count"] == 4
    assert report["column_count"] == 2
    assert report["read_only"] is True
    revenue, region = report["columns"]
    assert revenue["kind"] == "numeric"
    assert revenue["min"] == 10
    assert revenue["max"] == 30
    assert revenue["mean"] == 20
    assert revenue["missing"] == 1
    assert region["kind"] == "categorical"
    assert region["unique"] == 2
    assert source.read_text(encoding="utf-8").startswith("revenue")


def test_workspace_csv_analysis_enforces_path_type_and_row_bounds(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "notes.txt").write_text("not a csv", encoding="utf-8")
    with pytest.raises(ValueError):
        service.analyze_csv("notes.txt")
    with pytest.raises(ValueError):
        service.analyze_csv("notes.txt", max_rows=10001)
    with pytest.raises(FileScopeError):
        service.analyze_csv("../outside.csv")


def test_workspace_csv_analysis_marks_truncated_data(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "many.csv").write_text("value\n1\n2\n3\n", encoding="utf-8")
    report = service.analyze_csv("many.csv", max_rows=2)
    assert report["row_count"] == 2
    assert report["truncated"] is True


def test_workspace_reads_docx_text_without_executing_embedded_content(tmp_path: Path):
    import zipfile

    service = WorkspaceFileService(tmp_path)
    document = tmp_path / "brief.docx"
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body><w:p><w:r><w:t>JARVIS project brief</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Second paragraph</w:t></w:r></w:p></w:body></w:document>'
    )
    with zipfile.ZipFile(document, "w") as archive:
        archive.writestr("word/document.xml", xml)
    result = service.read_document("brief.docx")
    assert result["format"] == "docx"
    assert result["text"] == "JARVIS project brief\nSecond paragraph"
    assert result["read_only"] is True


def test_workspace_document_reader_rejects_unsupported_or_invalid_files(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "malware.exe").write_bytes(b"not a document")
    (tmp_path / "broken.docx").write_bytes(b"not a zip")
    with pytest.raises(ValueError, match="Supported document formats"):
        service.read_document("malware.exe")
    with pytest.raises(ValueError, match="invalid"):
        service.read_document("broken.docx")
    with pytest.raises(FileScopeError):
        service.read_document("../outside.docx")


def test_workspace_create_text_is_create_only_and_verifies_content(tmp_path: Path):
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "src").mkdir()
    result = service.create_text("src/new_module.py", "VALUE = 42\n")
    assert result["created"] is True
    assert result["verified"] is True
    assert (tmp_path / "src" / "new_module.py").read_text(encoding="utf-8") == "VALUE = 42\n"
    with pytest.raises(ValueError, match="overwrite"):
        service.create_text("src/new_module.py", "VALUE = 0")
    with pytest.raises(ValueError, match="extension"):
        service.create_text("src/launch.exe", "not executable")
