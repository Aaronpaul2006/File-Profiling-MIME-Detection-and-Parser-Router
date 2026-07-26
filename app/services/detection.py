import mimetypes
import os
from typing import Optional, List
import magic

from app.models.file_reference import FileReference
from app.models.profile import ProfileResponse, ExtractedProfile
from app.services.pdf_profiler import analyze_pdf
from app.services.language_detector import detect_language_candidates
from app.core.rules_engine import default_rule_engine
from app.core.persistence import default_decision_repository

mimetypes.init()

CUSTOM_EXT_MAP = {
    ".txt": ["text/plain"],
    ".pdf": ["application/pdf"],
    ".png": ["image/png"],
    ".jpg": ["image/jpeg"],
    ".jpeg": ["image/jpeg"],
    ".json": ["application/json", "text/plain"],
    ".csv": ["text/csv", "text/plain"],
    ".html": ["text/html"],
}


def is_extension_matching_mime(extension: str, detected_mime: str) -> bool:
    ext = extension.strip().lower()
    if not ext.startswith("."):
        ext = f".{ext}"

    detected_mime_clean = detected_mime.split(";")[0].strip().lower()

    if ext in CUSTOM_EXT_MAP:
        if detected_mime_clean in CUSTOM_EXT_MAP[ext]:
            return True

    guessed_mime, _ = mimetypes.guess_type(f"file{ext}")
    if guessed_mime:
        guessed_mime_clean = guessed_mime.split(";")[0].strip().lower()
        if guessed_mime_clean == detected_mime_clean:
            return True
        if guessed_mime_clean.startswith("text/") and detected_mime_clean.startswith("text/"):
            return True

    all_exts = [e.lower() for e in mimetypes.guess_all_extensions(detected_mime_clean)]
    if ext in all_exts:
        return True

    if guessed_mime:
        return False

    return True


class DetectionService:
    """
    Service for MIME detection, spoofing defense, PDF sampling, rule routing,
    and decision persistence.
    """

    def sniff_mime_type(self, storage_path: str) -> str:
        if not os.path.exists(storage_path):
            raise FileNotFoundError(f"File not found at storage path: {storage_path}")

        mime_type = magic.from_file(storage_path, mime=True)
        return mime_type.split(";")[0].strip().lower()

    def profile_file(self, reference: FileReference) -> ProfileResponse:
        storage_path = reference.storage_path
        detected_mime = self.sniff_mime_type(storage_path)

        # 1. Compute Mismatch flag
        mismatch = False

        if reference.declared_mime_type:
            decl_mime = reference.declared_mime_type.split(";")[0].strip().lower()
            if decl_mime != detected_mime:
                mismatch = True

        ext_to_check: Optional[str] = reference.declared_extension
        if not ext_to_check and reference.original_filename and "." in reference.original_filename:
            ext_to_check = "." + reference.original_filename.rsplit(".", 1)[1]
        elif not ext_to_check and reference.storage_path and "." in reference.storage_path:
            ext_to_check = "." + reference.storage_path.rsplit(".", 1)[1]

        if ext_to_check:
            if not is_extension_matching_mime(ext_to_check, detected_mime):
                mismatch = True

        # Defaults for extracted profile
        page_count: Optional[int] = None
        encrypted: Optional[bool] = None
        corrupt: bool = False
        native_text_ratio: Optional[float] = None
        image_only_page_ratio: Optional[float] = None
        language_candidates: List[str] = []

        # 2. PDF Specific Extraction & Sampling
        if detected_mime == "application/pdf":
            pdf_result = analyze_pdf(storage_path)
            page_count = pdf_result.page_count
            encrypted = pdf_result.encrypted
            corrupt = pdf_result.corrupt
            native_text_ratio = pdf_result.native_text_ratio
            image_only_page_ratio = pdf_result.image_only_page_ratio

            if pdf_result.extracted_text:
                language_candidates = detect_language_candidates(pdf_result.extracted_text)
        else:
            encrypted = False
            if detected_mime.startswith("text/") or detected_mime in ("application/json", "application/xml"):
                try:
                    with open(storage_path, "r", encoding="utf-8", errors="ignore") as f:
                        sample_text = f.read(4096)
                        language_candidates = detect_language_candidates(sample_text)
                except Exception:
                    corrupt = True

        extracted_profile = ExtractedProfile(
            reference_id=reference.reference_id,
            detected_mime_type=detected_mime,
            declared_mime_type=reference.declared_mime_type,
            declared_extension=reference.declared_extension,
            mismatch=mismatch,
            page_count=page_count,
            encrypted=encrypted,
            corrupt=corrupt,
            language_candidates=language_candidates,
            native_text_ratio=native_text_ratio,
            image_only_page_ratio=image_only_page_ratio,
        )

        # 3. Rule Engine Routing Decision
        eval_res = default_rule_engine.evaluate(extracted_profile)

        # 4. Persist Routing Decision
        default_decision_repository.save_decision(
            reference_id=reference.reference_id,
            route=eval_res.route,
            confidence=eval_res.confidence,
            matched_rule=eval_res.matched_rule,
            route_version=eval_res.route_version,
            warnings=eval_res.warnings,
        )

        # 5. Build Complete ProfileResponse
        return ProfileResponse(
            reference_id=reference.reference_id,
            route=eval_res.route,
            confidence=eval_res.confidence,
            matched_rule=eval_res.matched_rule,
            route_version=eval_res.route_version,
            warnings=eval_res.warnings,
            profile=extracted_profile,
        )


default_detection_service = DetectionService()
