import pytest
import yaml
from app.core.rules_engine import RuleEngine
from app.models.route import Route
from app.models.profile import ExtractedProfile


def test_load_routing_rules_yaml():
    engine = RuleEngine("rules/routing_rules.yaml")
    assert engine.route_version == "1.0.0"
    assert len(engine.rules) > 0
    for rule in engine.rules:
        assert isinstance(rule.id, str)
        assert isinstance(rule.route, Route)
        assert isinstance(rule.confidence, float)
        assert isinstance(rule.conditions, dict)


def test_routing_decisions_for_various_profiles():
    engine = RuleEngine("rules/routing_rules.yaml")

    # Native PDF
    native_pdf_profile = ExtractedProfile(
        reference_id="ref-1",
        detected_mime_type="application/pdf",
        mismatch=False,
        native_text_ratio=0.9,
        image_only_page_ratio=0.1,
    )
    res = engine.evaluate(native_pdf_profile)
    assert res.route == Route.PDF_NATIVE
    assert res.matched_rule == "pdf-native-high-text"
    assert res.confidence == 0.95
    assert res.route_version == "1.0.0"

    # Scanned PDF
    scanned_pdf_profile = ExtractedProfile(
        reference_id="ref-2",
        detected_mime_type="application/pdf",
        mismatch=False,
        native_text_ratio=0.0,
        image_only_page_ratio=1.0,
    )
    res = engine.evaluate(scanned_pdf_profile)
    assert res.route == Route.PDF_SCANNED
    assert res.matched_rule == "pdf-scanned-high-image"
    assert res.confidence == 0.95

    # DOCX
    docx_profile = ExtractedProfile(
        reference_id="ref-3",
        detected_mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        mismatch=False,
    )
    res = engine.evaluate(docx_profile)
    assert res.route == Route.DOCX_NATIVE
    assert res.matched_rule == "docx-native"
    assert res.confidence == 0.85


def test_quarantine_for_security_flags():
    engine = RuleEngine("rules/routing_rules.yaml")

    # Encrypted
    encrypted_profile = ExtractedProfile(
        reference_id="ref-enc",
        detected_mime_type="application/pdf",
        mismatch=False,
        encrypted=True,
    )
    res_enc = engine.evaluate(encrypted_profile)
    assert res_enc.route == Route.QUARANTINE
    assert res_enc.matched_rule == "quarantine-encrypted"
    assert res_enc.confidence == 1.0
    assert any("encrypted" in w.lower() for w in res_enc.warnings)

    # Corrupt
    corrupt_profile = ExtractedProfile(
        reference_id="ref-corrupt",
        detected_mime_type="application/pdf",
        mismatch=False,
        corrupt=True,
    )
    res_corrupt = engine.evaluate(corrupt_profile)
    assert res_corrupt.route == Route.QUARANTINE
    assert res_corrupt.matched_rule == "quarantine-corrupt"
    assert res_corrupt.confidence == 1.0
    assert any("corrupt" in w.lower() for w in res_corrupt.warnings)

    # Mismatch (Spoofing)
    mismatch_profile = ExtractedProfile(
        reference_id="ref-mismatch",
        detected_mime_type="text/plain",
        declared_mime_type="application/pdf",
        mismatch=True,
    )
    res_mismatch = engine.evaluate(mismatch_profile)
    assert res_mismatch.route == Route.QUARANTINE
    assert res_mismatch.matched_rule == "quarantine-mismatch"
    assert res_mismatch.confidence == 1.0
    assert any("mismatch" in w.lower() for w in res_mismatch.warnings)


def test_unmatched_profile_returns_unsupported():
    engine = RuleEngine("rules/routing_rules.yaml")
    unrecognized_profile = ExtractedProfile(
        reference_id="ref-unknown",
        detected_mime_type="audio/mp3",
        mismatch=False,
    )
    res = engine.evaluate(unrecognized_profile)
    assert res.route == Route.UNSUPPORTED
    assert res.matched_rule == "no_match"
    assert res.confidence == 0.0
    assert any("no matching routing rule" in w.lower() for w in res.warnings)


def test_yaml_only_rule_addition(tmp_path):
    with open("rules/routing_rules.yaml", "r", encoding="utf-8") as f:
        yaml_content = yaml.safe_load(f)

    temp_yaml_file = tmp_path / "routing_rules.yaml"
    with open(temp_yaml_file, "w", encoding="utf-8") as f:
        yaml.dump(yaml_content, f)

    engine = RuleEngine(str(temp_yaml_file))

    markdown_profile = ExtractedProfile(
        reference_id="ref-md",
        detected_mime_type="text/markdown",
        mismatch=False,
    )
    res_before = engine.evaluate(markdown_profile)
    assert res_before.route == Route.UNSUPPORTED
    assert res_before.matched_rule == "no_match"

    yaml_content["rules"].insert(
        0,
        {
            "id": "markdown-custom-rule",
            "route": "DOCX_NATIVE",
            "confidence": 0.9,
            "conditions": {"mime_type": "text/markdown"},
        },
    )
    with open(temp_yaml_file, "w", encoding="utf-8") as f:
        yaml.dump(yaml_content, f)

    engine.load_rules()

    res_after = engine.evaluate(markdown_profile)
    assert res_after.route == Route.DOCX_NATIVE
    assert res_after.matched_rule == "markdown-custom-rule"
    assert res_after.confidence == 0.9
