import pytest
import pypdf
from fastapi.testclient import TestClient
from app.main import app
from app.core.repository import default_repository
from app.models.file_reference import FileReference
from app.models.route import Route

client = TestClient(app)


@pytest.fixture
def sample_text_file(tmp_path):
    file_path = tmp_path / "sample.txt"
    file_path.write_text("Hello, this is a plain text file content in English for testing.")
    return str(file_path)


@pytest.fixture
def native_text_pdf(tmp_path):
    file_path = tmp_path / "native_text.pdf"
    pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length 70 >>\nstream\nBT /F1 12 Tf 100 700 Td (This is a native text document written in English.) Tj ET\nendstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000246 00000 n \n0000000366 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n440\n%%EOF\n"
    )
    file_path.write_bytes(pdf_bytes)
    return str(file_path)


@pytest.fixture
def scanned_image_pdf(tmp_path):
    file_path = tmp_path / "scanned_image.pdf"
    pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /XObject << /Im1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length 17 >>\nstream\nq 100 0 0 100 0 0 cm /Im1 Do Q\nendstream\nendobj\n"
        b"5 0 obj\n<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Length 3 >>\nstream\n\xff\x00\x00endstream\nendobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000242 00000 n \n0000000309 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n460\n%%EOF\n"
    )
    file_path.write_bytes(pdf_bytes)
    return str(file_path)


@pytest.fixture
def encrypted_pdf(tmp_path):
    file_path = tmp_path / "encrypted.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("super_secret_password")
    with open(file_path, "wb") as f:
        writer.write(f)
    return str(file_path)


@pytest.fixture
def corrupt_pdf(tmp_path):
    file_path = tmp_path / "corrupt.pdf"
    file_path.write_bytes(b"%PDF-1.4\nTRUNCATED_AND_CORRUPTED_RAW_BYTES_123456789")
    return str(file_path)


@pytest.fixture
def spoofed_pdf_file(tmp_path):
    file_path = tmp_path / "fake_document.pdf"
    file_path.write_text("This is purely plain text masquerading as a PDF file.")
    return str(file_path)


def test_profile_matching_text_file(sample_text_file):
    ref_id = "ref-text-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=sample_text_file,
        declared_mime_type="text/plain",
        declared_extension="txt",
        original_filename="sample.txt",
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["reference_id"] == ref_id
    assert data["detected_mime_type"] == "text/plain"
    assert data["mismatch"] is False
    assert data["route"] == Route.UNSUPPORTED


def test_profile_native_text_pdf(native_text_pdf):
    ref_id = "ref-pdf-native-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=native_text_pdf,
        declared_mime_type="application/pdf",
        declared_extension="pdf",
        original_filename="native_text.pdf",
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["reference_id"] == ref_id
    assert data["detected_mime_type"] == "application/pdf"
    assert data["mismatch"] is False
    assert data["route"] == Route.PDF_NATIVE
    assert data["matched_rule_id"] == "pdf-native-high-text"


def test_profile_scanned_image_pdf(scanned_image_pdf):
    ref_id = "ref-pdf-scanned-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=scanned_image_pdf,
        declared_mime_type="application/pdf",
        declared_extension="pdf",
        original_filename="scanned_image.pdf",
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["reference_id"] == ref_id
    assert data["detected_mime_type"] == "application/pdf"
    assert data["mismatch"] is False
    assert data["route"] == Route.PDF_SCANNED
    assert data["matched_rule_id"] == "pdf-scanned-high-image"


def test_profile_encrypted_pdf(encrypted_pdf):
    ref_id = "ref-pdf-encrypted-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=encrypted_pdf,
        declared_mime_type="application/pdf",
        declared_extension="pdf",
        original_filename="encrypted.pdf",
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["reference_id"] == ref_id
    assert data["detected_mime_type"] == "application/pdf"
    assert data["encrypted"] is True
    assert data["route"] == Route.QUARANTINE
    assert data["matched_rule_id"] == "quarantine-encrypted"


def test_profile_corrupt_pdf(corrupt_pdf):
    ref_id = "ref-pdf-corrupt-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=corrupt_pdf,
        declared_mime_type="application/pdf",
        declared_extension="pdf",
        original_filename="corrupt.pdf",
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["reference_id"] == ref_id
    assert data["corrupt"] is True
    assert data["route"] == Route.QUARANTINE
    assert data["matched_rule_id"] == "quarantine-corrupt"


def test_profile_mismatched_spoofed_file(spoofed_pdf_file):
    ref_id = "ref-spoofed-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=spoofed_pdf_file,
        declared_mime_type="application/pdf",
        declared_extension="pdf",
        original_filename="fake_document.pdf",
    )
    default_repository.save(ref)

    response = client.post("/profile", json={"reference_id": ref_id})
    assert response.status_code == 200
    data = response.json()
    assert data["reference_id"] == ref_id
    assert data["detected_mime_type"] == "text/plain"
    assert data["mismatch"] is True
    assert data["route"] == Route.QUARANTINE
    assert data["matched_rule_id"] == "quarantine-mismatch"


def test_profile_unknown_reference_id():
    response = client.post("/profile", json={"reference_id": "non-existent-id"})
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()
