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


def test_profile_populated_response_fields(native_text_pdf):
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

    # Assert top-level requirement 7 fields are populated
    assert data["reference_id"] == ref_id
    assert data["route"] == Route.PDF_NATIVE
    assert isinstance(data["confidence"], float)
    assert data["confidence"] == 0.95
    assert data["matched_rule"] == "pdf-native-high-text"
    assert isinstance(data["route_version"], str)
    assert data["route_version"] == "1.0.0"
    assert isinstance(data["warnings"], list)

    # Assert nested profile object fields from Phases 1-2
    prof = data["profile"]
    assert prof["reference_id"] == ref_id
    assert prof["detected_mime_type"] == "application/pdf"
    assert prof["mismatch"] is False
    assert prof["page_count"] == 1
    assert prof["encrypted"] is False
    assert prof["corrupt"] is False
    assert prof["native_text_ratio"] >= 0.8


def test_profile_persistence_and_lookup(native_text_pdf):
    ref_id = "ref-persist-lookup-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=native_text_pdf,
        declared_mime_type="application/pdf",
        declared_extension="pdf",
        original_filename="native_text.pdf",
    )
    default_repository.save(ref)

    # 1. Post to /profile
    post_res = client.post("/profile", json={"reference_id": ref_id})
    assert post_res.status_code == 200
    post_data = post_res.json()

    # 2. Get decision from /decisions/{reference_id}
    get_res = client.get(f"/decisions/{ref_id}")
    assert get_res.status_code == 200
    get_data = get_res.json()

    # Assert persisted record matches profile output
    assert get_data["reference_id"] == ref_id
    assert get_data["route"] == post_data["route"]
    assert get_data["confidence"] == post_data["confidence"]
    assert get_data["matched_rule"] == post_data["matched_rule"]
    assert get_data["route_version"] == post_data["route_version"]
    assert get_data["warnings"] == post_data["warnings"]
    assert "timestamp" in get_data


def test_route_version_change_reflected_in_decision(tmp_path, sample_text_file):
    # Prepare custom YAML file with version "2.5.0"
    with open("rules/routing_rules.yaml", "r", encoding="utf-8") as f:
        yaml_content = yaml.safe_load(f)

    yaml_content["version"] = "2.5.0"
    custom_yaml_path = tmp_path / "custom_rules.yaml"
    with open(custom_yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(yaml_content, f)

    # Reload rule engine with version "2.5.0"
    default_rule_engine.load_rules(str(custom_yaml_path))

    ref_id = "ref-version-change-001"
    ref = FileReference(
        reference_id=ref_id,
        storage_path=sample_text_file,
        declared_mime_type="text/plain",
        declared_extension="txt",
    )
    default_repository.save(ref)

    # Execute profiling
    post_res = client.post("/profile", json={"reference_id": ref_id})
    assert post_res.status_code == 200
    post_data = post_res.json()

    assert post_data["route_version"] == "2.5.0"

    # Verify persisted decision reflects "2.5.0"
    get_res = client.get(f"/decisions/{ref_id}")
    assert get_res.status_code == 200
    assert get_res.json()["route_version"] == "2.5.0"

    # Reset default_rule_engine back to default routing_rules.yaml
    default_rule_engine.load_rules()


def test_get_decision_not_found():
    response = client.get("/decisions/non-existent-ref-id")
    assert response.status_code == 404
    assert "no routing decision found" in response.json()["detail"].lower()
