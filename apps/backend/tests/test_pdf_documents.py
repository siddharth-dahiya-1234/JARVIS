from pathlib import Path

import pytest

from jarvis.files import FileScopeError, WorkspaceFileService


def _minimal_pdf(text: str = "JARVIS PDF extraction test") -> bytes:
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
    ]
    stream = f"BT /F1 12 Tf 20 240 Td ({text}) Tj ET".encode("ascii")
    objects.append(b"5 0 obj << /Length " + str(len(stream)).encode() + b" >> stream\n" + stream + b"\nendstream endobj")
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(output))
        output.extend(obj + b"\n")
    xref = len(output)
    output.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n")
    output.extend(f"{xref}\n%%EOF".encode("ascii"))
    return bytes(output)


def test_pdf_text_extraction_preserves_page_number(tmp_path: Path) -> None:
    pytest.importorskip("pypdf")
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "sample.pdf").write_bytes(_minimal_pdf())
    result = service.read_document("sample.pdf")
    assert result["format"] == "pdf"
    assert result["page_count"] == 1
    assert "[Page 1]" in result["text"]
    assert "JARVIS PDF extraction test" in result["text"]
    assert result["read_only"] is True


def test_pdf_rejects_invalid_header(tmp_path: Path) -> None:
    service = WorkspaceFileService(tmp_path)
    (tmp_path / "broken.pdf").write_bytes(b"not a PDF")
    with pytest.raises(ValueError, match="valid PDF header"):
        service.read_document("broken.pdf")


def test_pdf_rejects_workspace_path_traversal(tmp_path: Path) -> None:
    service = WorkspaceFileService(tmp_path)
    with pytest.raises(FileScopeError):
        service.read_document("../outside.pdf")
