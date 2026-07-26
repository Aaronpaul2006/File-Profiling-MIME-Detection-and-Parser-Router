"""
Acceptance Test Suite for wp02-file-router

Synthetic Fixture Generation Documentation:
-------------------------------------------
1. PDF Native: Built via PDF 1.4 specification text streams (BT ... Tj ET) containing extractable text layers (> 20 chars).
2. PDF Scanned: Built via PDF 1.4 XObject image streams (q ... /Im1 Do Q) with empty text layers.
3. PDF Mixed: Built as multi-page PDF 1.4 documents containing 50% native text pages and 50% image-only pages.
4. Encrypted PDF: Generated programmatically using pypdf.PdfWriter.encrypt().
5. Corrupt PDF: Truncated binary header without valid xref table or trailer.
6. Office Native (DOCX, XLSX, PPTX): Zip container binaries created via Python zipfile module.
7. Office Legacy (DOC, XLS, PPT): OLE Compound Document binaries with 512-byte padded magic header.
8. Images (PNG, JPEG, TIFF): Binary payloads starting with standard Magic headers (\x89PNG, \xff\xd8\xff, II*\x00).
9. Mismatched files: Plain text files disguised with document extensions (.pdf, .docx, .png).
10. Unsupported files: Binary payloads for audio (MP3/WAV), video (MP4), or executables (ELF).
"""

import io
import zipfile
import pytest
import yaml
import pypdf
from fastapi.testclient import TestClient
from app.main import app
from app.core.repository import default_repository
from app.core.rules_engine import default_rule_engine
from app.models.file_reference import FileReference
from app.models.route import Route

client = TestClient(app)

# Helper functions for synthetic fixture generation
def make_pdf_native_bytes(text_content: str = "This is a native text document written in English for profiling purposes.") -> bytes:
    stream_bytes = f"BT /F1 12 Tf 100 700 Td ({text_content}) Tj ET\n".encode("utf-8")
    stream_len = len(stream_bytes)
    pdf_header = (
        "%PDF-1.4\n"
        "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        f"4 0 obj\n<< /Length {stream_len} >>\nstream\n"
    )
    pdf_footer = (
        "\nendstream\nendobj\n"
        "5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        "xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000246 00000 n \n0000000366 00000 n \n"
        "trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n440\n%%EOF\n"
    )
    return pdf_header.encode("utf-8") + stream_bytes + pdf_footer.encode("utf-8")

def make_pdf_scanned_bytes() -> bytes:
    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /XObject << /Im1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length 17 >>\nstream\nq 100 0 0 100 0 0 cm /Im1 Do Q\nendstream\nendobj\n"
        b"5 0 obj\n<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Length 3 >>\nstream\n\xff\x00\x00endstream\nendobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000242 00000 n \n0000000309 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n460\n%%EOF\n"
    )

def make_pdf_mixed_bytes() -> bytes:
    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R 6 0 R] /Count 2 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length 70 >>\nstream\nBT /F1 12 Tf 100 700 Td (This is page one native text content in English.) Tj ET\nendstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        b"6 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 7 0 R /Resources << /XObject << /Im1 8 0 R >> >> >>\nendobj\n"
        b"7 0 obj\n<< /Length 17 >>\nstream\nq 100 0 0 100 0 0 cm /Im1 Do Q\nendstream\nendobj\n"
        b"8 0 obj\n<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Length 3 >>\nstream\n\xff\x00\x00endstream\nendobj\n"
        b"xref\n0 9\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000122 00000 n \n0000000253 00000 n \n0000000373 00000 n \n0000000440 00000 n \n0000000570 00000 n \n0000000637 00000 n \n"
        b"trailer\n<< /Size 9 /Root 1 0 R >>\nstartxref\n788\n%%EOF\n"
    )

def make_png_bytes() -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00"
        b"\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )

def make_jpeg_bytes() -> bytes:
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"

def make_tiff_bytes() -> bytes:
    return b"II*\x00\x08\x00\x00\x00\x00\x00\x00\x00\x00\x00"

def make_ole_bytes() -> bytes:
    return b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + (b"\x00" * 504)

def make_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("content.txt", "sample")
    return buf.getvalue()

def make_mp3_bytes() -> bytes:
    return b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x44" + (b"\x00" * 200)


# Parameterized Test Corpus: 46 Test Cases covering all 13 approved routes
ACCEPTANCE_CORPUS = [
    # 1-5: PDF Native
    ("pdf_native_1", make_pdf_native_bytes("Native text sample 1 with more than 20 chars"), "application/pdf", "pdf", "sample1.pdf", Route.PDF_NATIVE),
    ("pdf_native_2", make_pdf_native_bytes("Native text sample 2 with more than 20 chars"), "application/pdf", "pdf", "sample2.pdf", Route.PDF_NATIVE),
    ("pdf_native_3", make_pdf_native_bytes("El documento contiene texto en español para pruebas."), "application/pdf", "pdf", "spanish.pdf", Route.PDF_NATIVE),
    ("pdf_native_4", make_pdf_native_bytes("Le document contient du texte en français pour les tests."), "application/pdf", "pdf", "french.pdf", Route.PDF_NATIVE),
    ("pdf_native_5", make_pdf_native_bytes("Die Datei enthält deutschen Text für Validierung."), "application/pdf", "pdf", "german.pdf", Route.PDF_NATIVE),

    # 6-9: PDF Scanned
    ("pdf_scanned_1", make_pdf_scanned_bytes(), "application/pdf", "pdf", "scan1.pdf", Route.PDF_SCANNED),
    ("pdf_scanned_2", make_pdf_scanned_bytes(), "application/pdf", "pdf", "scan2.pdf", Route.PDF_SCANNED),
    ("pdf_scanned_3", make_pdf_scanned_bytes(), "application/pdf", "pdf", "invoice_scan.pdf", Route.PDF_SCANNED),
    ("pdf_scanned_4", make_pdf_scanned_bytes(), "application/pdf", "pdf", "receipt_scan.pdf", Route.PDF_SCANNED),

    # 10-13: PDF Mixed
    ("pdf_mixed_1", make_pdf_mixed_bytes(), "application/pdf", "pdf", "mixed1.pdf", Route.PDF_MIXED),
    ("pdf_mixed_2", make_pdf_mixed_bytes(), "application/pdf", "pdf", "mixed2.pdf", Route.PDF_MIXED),
    ("pdf_mixed_3", make_pdf_mixed_bytes(), "application/pdf", "pdf", "report_mixed.pdf", Route.PDF_MIXED),
    ("pdf_mixed_4", make_pdf_mixed_bytes(), "application/pdf", "pdf", "article_mixed.pdf", Route.PDF_MIXED),

    # 14-16: DOCX Native
    ("docx_1", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx", "doc1.docx", Route.DOCX_NATIVE),
    ("docx_2", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx", "letter.docx", Route.DOCX_NATIVE),
    ("docx_3", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx", "contract.docx", Route.DOCX_NATIVE),

    # 17-19: DOC Legacy
    ("doc_legacy_1", make_ole_bytes(), "application/msword", "doc", "old1.doc", Route.DOC_LEGACY),
    ("doc_legacy_2", make_ole_bytes(), "application/msword", "doc", "memo.doc", Route.DOC_LEGACY),
    ("doc_legacy_3", make_ole_bytes(), "application/msword", "doc", "archive.doc", Route.DOC_LEGACY),

    # 20-22: XLSX Native
    ("xlsx_1", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx", "sheet1.xlsx", Route.XLSX_NATIVE),
    ("xlsx_2", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx", "budget.xlsx", Route.XLSX_NATIVE),
    ("xlsx_3", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx", "data.xlsx", Route.XLSX_NATIVE),

    # 23-25: XLS Legacy
    ("xls_legacy_1", make_ole_bytes(), "application/vnd.ms-excel", "xls", "finance.xls", Route.XLS_LEGACY),
    ("xls_legacy_2", make_ole_bytes(), "application/vnd.ms-excel", "xls", "taxes.xls", Route.XLS_LEGACY),
    ("xls_legacy_3", make_ole_bytes(), "application/vnd.ms-excel", "xls", "sheet2003.xls", Route.XLS_LEGACY),

    # 26-28: PPTX Native
    ("pptx_1", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx", "deck.pptx", Route.PPTX_NATIVE),
    ("pptx_2", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx", "slides.pptx", Route.PPTX_NATIVE),
    ("pptx_3", make_zip_bytes(), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx", "pitch.pptx", Route.PPTX_NATIVE),

    # 29-31: PPT Legacy
    ("ppt_legacy_1", make_ole_bytes(), "application/vnd.ms-powerpoint", "ppt", "pres.ppt", Route.PPT_LEGACY),
    ("ppt_legacy_2", make_ole_bytes(), "application/vnd.ms-powerpoint", "ppt", "talk.ppt", Route.PPT_LEGACY),
    ("ppt_legacy_3", make_ole_bytes(), "application/vnd.ms-powerpoint", "ppt", "old_slides.ppt", Route.PPT_LEGACY),

    # 32-34: IMAGE Document (TIFF)
    ("tiff_1", make_tiff_bytes(), "image/tiff", "tif", "scan1.tif", Route.IMAGE_DOCUMENT),
    ("tiff_2", make_tiff_bytes(), "image/tiff", "tiff", "scan2.tiff", Route.IMAGE_DOCUMENT),
    ("tiff_3", make_tiff_bytes(), "image/tiff", "tiff", "archive_scan.tiff", Route.IMAGE_DOCUMENT),

    # 35-37: IMAGE General (PNG / JPEG)
    ("png_1", make_png_bytes(), "image/png", "png", "photo.png", Route.IMAGE_GENERAL),
    ("jpeg_1", make_jpeg_bytes(), "image/jpeg", "jpg", "photo.jpg", Route.IMAGE_GENERAL),
    ("jpeg_2", make_jpeg_bytes(), "image/jpeg", "jpeg", "picture.jpeg", Route.IMAGE_GENERAL),

    # 38-42: QUARANTINE (Spoofed / Mismatched files)
    ("spoofed_pdf", b"Plain text disguised as PDF", "application/pdf", "pdf", "spoofed.pdf", Route.QUARANTINE),
    ("spoofed_png", b"Plain text disguised as PNG", "image/png", "png", "spoofed.png", Route.QUARANTINE),
    ("spoofed_docx", b"Plain text disguised as DOCX", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx", "spoofed.docx", Route.QUARANTINE),
    ("spoofed_xlsx", b"Plain text disguised as XLSX", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx", "spoofed.xlsx", Route.QUARANTINE),
    ("spoofed_tiff", b"Plain text disguised as TIFF", "image/tiff", "tiff", "spoofed.tiff", Route.QUARANTINE),

    # 43-46: UNSUPPORTED (Unroutable media/binary formats)
    ("mp3_audio", make_mp3_bytes(), "audio/mpeg", "mp3", "song.mp3", Route.UNSUPPORTED),
    ("mp4_video", b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom", "video/mp4", "mp4", "video.mp4", Route.UNSUPPORTED),
    ("wav_audio", b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00", "audio/wav", "wav", "audio.wav", Route.UNSUPPORTED),
    ("elf_binary", b"\x7fELF\x02\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00", "application/x-executable", "bin", "app.bin", Route.UNSUPPORTED),
]


@pytest.mark.parametrize("ref_id,file_bytes,declared_mime,declared_ext,filename,expected_route", ACCEPTANCE_CORPUS)
def test_acceptance_corpus_parameterized(tmp_path, ref_id, file_bytes, declared_mime, declared_ext, filename, expected_route):
    """
    Acceptance Test 1: Parameterized evaluation of 46 test cases covering all 13 approved routes.
    """
    file_path = tmp_path / filename
    file_path.write_bytes(file_bytes)

    ref = FileReference(
        reference_id=ref_id,
        storage_path=str(file_path),
        declared_mime_type=declared_mime,
        declared_extension=declared_ext,
        original_filename=filename,
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["route"] == expected_route


def test_acceptance_extension_mismatch_quarantine(tmp_path):
    """
    Acceptance Test 2: File with intentionally incorrect extension is detected as mismatch and routed to QUARANTINE.
    """
    file_path = tmp_path / "fake_invoice.pdf"
    file_path.write_text("This is plain text pretending to be a PDF invoice document.")

    ref_id = "acc-mismatch-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=str(file_path),
        declared_mime_type="application/pdf",
        declared_extension="pdf",
        original_filename="fake_invoice.pdf",
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["profile"]["mismatch"] is True
    assert data["route"] == Route.QUARANTINE
    assert data["matched_rule"] == "quarantine-mismatch"


def test_acceptance_pdf_classification(tmp_path):
    """
    Acceptance Test 3: Native, scanned, and mixed PDF examples are identified via native_text_ratio / image_only_page_ratio
    and routed to PDF_NATIVE, PDF_SCANNED, or PDF_MIXED respectively.
    """
    # 1. Native PDF
    path_native = tmp_path / "native.pdf"
    path_native.write_bytes(make_pdf_native_bytes("Native text sample for acceptance testing."))
    ref_native = FileReference(reference_id="acc-pdf-native", storage_path=str(path_native), declared_mime_type="application/pdf", declared_extension="pdf")
    default_repository.save(ref_native)
    res_native = client.post("/profile", json={"reference_id": "acc-pdf-native"}).json()
    assert res_native["route"] == Route.PDF_NATIVE
    assert res_native["profile"]["native_text_ratio"] >= 0.7

    # 2. Scanned PDF
    path_scanned = tmp_path / "scanned.pdf"
    path_scanned.write_bytes(make_pdf_scanned_bytes())
    ref_scanned = FileReference(reference_id="acc-pdf-scanned", storage_path=str(path_scanned), declared_mime_type="application/pdf", declared_extension="pdf")
    default_repository.save(ref_scanned)
    res_scanned = client.post("/profile", json={"reference_id": "acc-pdf-scanned"}).json()
    assert res_scanned["route"] == Route.PDF_SCANNED
    assert res_scanned["profile"]["image_only_page_ratio"] >= 0.7

    # 3. Mixed PDF
    path_mixed = tmp_path / "mixed.pdf"
    path_mixed.write_bytes(make_pdf_mixed_bytes())
    ref_mixed = FileReference(reference_id="acc-pdf-mixed", storage_path=str(path_mixed), declared_mime_type="application/pdf", declared_extension="pdf")
    default_repository.save(ref_mixed)
    res_mixed = client.post("/profile", json={"reference_id": "acc-pdf-mixed"}).json()
    assert res_mixed["route"] == Route.PDF_MIXED
    assert res_mixed["matched_rule"] == "pdf-mixed"


def test_acceptance_encrypted_and_corrupt_files(tmp_path):
    """
    Acceptance Test 4: Password-protected and corrupt files are flagged (encrypted/corrupt) and routed to QUARANTINE without crashing (non-500).
    """
    # Encrypted PDF
    enc_path = tmp_path / "protected.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("secret_pass")
    with open(enc_path, "wb") as f:
        writer.write(f)

    ref_enc = FileReference(reference_id="acc-enc-001", storage_path=str(enc_path), declared_mime_type="application/pdf", declared_extension="pdf")
    default_repository.save(ref_enc)
    res_enc = client.post("/profile", json={"reference_id": "acc-enc-001"})
    assert res_enc.status_code == 200
    data_enc = res_enc.json()
    assert data_enc["profile"]["encrypted"] is True
    assert data_enc["route"] == Route.QUARANTINE

    # Corrupt File
    corrupt_path = tmp_path / "corrupt_data.pdf"
    corrupt_path.write_bytes(b"%PDF-1.4\nTRUNCATED_GARBAGE_BYTES_NO_XREF_TRAILER")
    ref_corrupt = FileReference(reference_id="acc-corrupt-001", storage_path=str(corrupt_path), declared_mime_type="application/pdf", declared_extension="pdf")
    default_repository.save(ref_corrupt)
    res_corrupt = client.post("/profile", json={"reference_id": "acc-corrupt-001"})
    assert res_corrupt.status_code == 200
    data_corrupt = res_corrupt.json()
    assert data_corrupt["profile"]["corrupt"] is True
    assert data_corrupt["route"] == Route.QUARANTINE


def test_acceptance_unsupported_input(tmp_path):
    """
    Acceptance Test 5: Unroutable input produces an explicit UNSUPPORTED route (not a crash).
    """
    mp3_path = tmp_path / "sample_audio.mp3"
    mp3_path.write_bytes(make_mp3_bytes())

    ref_id = "acc-unsupported-001"
    ref = FileReference(reference_id=ref_id, storage_path=str(mp3_path), declared_mime_type="audio/mpeg", declared_extension="mp3")
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["route"] == Route.UNSUPPORTED
    assert data["matched_rule"] == "no_match"
    assert data["confidence"] == 0.0


def test_acceptance_config_only_rule_addition(tmp_path):
    """
    Acceptance Test 6: Final acceptance check for configuration-only rule addition.
    Modifying YAML file only routes previously unsupported format to a specific target route without Python code changes.
    """
    with open("rules/routing_rules.yaml", "r", encoding="utf-8") as f:
        yaml_content = yaml.safe_load(f)

    temp_yaml = tmp_path / "custom_routing_rules.yaml"
    with open(temp_yaml, "w", encoding="utf-8") as f:
        yaml.dump(yaml_content, f)

    default_rule_engine.load_rules(str(temp_yaml))

    # Test file for text/markdown
    md_path = tmp_path / "notes.md"
    md_path.write_text("# Title\nThis is a markdown notes document.")
    ref_id = "acc-config-rule-001"
    ref = FileReference(reference_id=ref_id, storage_path=str(md_path), declared_mime_type="text/markdown", declared_extension="md")
    default_repository.save(ref)

    # 1. Before adding rule: returns UNSUPPORTED
    res_before = client.post("/profile", json={"reference_id": ref_id}).json()
    assert res_before["route"] == Route.UNSUPPORTED

    # 2. Add rule to YAML configuration ONLY
    yaml_content["rules"].insert(
        0,
        {
            "id": "markdown-to-docx-native",
            "route": "DOCX_NATIVE",
            "confidence": 0.9,
            "conditions": {"extensions": ["md"]},
        },
    )
    with open(temp_yaml, "w", encoding="utf-8") as f:
        yaml.dump(yaml_content, f)

    default_rule_engine.load_rules(str(temp_yaml))

    # 3. After reloading YAML: routes to DOCX_NATIVE without Python code changes
    res_after = client.post("/profile", json={"reference_id": ref_id}).json()
    assert res_after["route"] == Route.DOCX_NATIVE
    assert res_after["matched_rule"] == "markdown-to-docx-native"
    assert res_after["confidence"] == 0.9

    # Reset default_rule_engine back to standard routing_rules.yaml
    default_rule_engine.load_rules()
