from dataclasses import dataclass
from typing import Dict, Any, List, Optional
import os
import yaml
from app.models.route import Route
from app.models.profile import ExtractedProfile


# Confidence Scoring Approach:
# - Security Quarantine rules (corrupt, encrypted, mismatch): 1.0 (High confidence security flag).
# - Specific PDF sampling threshold matches (PDF_NATIVE / PDF_SCANNED): 0.95 (High quantitative confidence).
# - Standard MIME type exact matches (DOCX, XLSX, etc.): 0.85 (Standard rule confidence).
# - Unmatched / Unsupported fallback: 0.0 (Zero routing confidence).


@dataclass
class RoutingRule:
    id: str
    route: Route
    confidence: float
    conditions: Dict[str, Any]

    def matches(self, profile: ExtractedProfile) -> bool:
        c = self.conditions

        if "corrupt" in c and profile.corrupt != c["corrupt"]:
            return False

        if "encrypted" in c and profile.encrypted != c["encrypted"]:
            return False

        if "mismatch" in c and profile.mismatch != c["mismatch"]:
            return False

        if "extensions" in c:
            allowed_exts = [str(e).lower().lstrip(".") for e in c["extensions"]]
            prof_ext = (profile.declared_extension or "").lower().lstrip(".")
            if not prof_ext and profile.reference_id and "." in profile.reference_id:
                prof_ext = profile.reference_id.rsplit(".", 1)[1].lower()
            if prof_ext not in allowed_exts:
                return False

        if "mime_type" in c:
            if profile.detected_mime_type.lower() != str(c["mime_type"]).lower():
                return False

        if "mime_types" in c:
            allowed = [str(m).lower() for m in c["mime_types"]]
            if profile.detected_mime_type.lower() not in allowed:
                return False

        if "native_text_ratio_min" in c:
            if profile.native_text_ratio is None or profile.native_text_ratio < float(c["native_text_ratio_min"]):
                return False

        if "native_text_ratio_max" in c:
            if profile.native_text_ratio is None or profile.native_text_ratio > float(c["native_text_ratio_max"]):
                return False

        if "image_only_page_ratio_min" in c:
            if (
                profile.image_only_page_ratio is None
                or profile.image_only_page_ratio < float(c["image_only_page_ratio_min"])
            ):
                return False

        if "image_only_page_ratio_max" in c:
            if (
                profile.image_only_page_ratio is None
                or profile.image_only_page_ratio > float(c["image_only_page_ratio_max"])
            ):
                return False

        return True


@dataclass
class RoutingEvaluationResult:
    route: Route
    confidence: float
    matched_rule: str
    route_version: str
    warnings: List[str]


class RuleEngine:
    """
    Declarative YAML-based routing rule engine with version tracking, confidence scoring,
    and warning generation.
    """

    def __init__(self, rules_path: str = "rules/routing_rules.yaml"):
        self.rules_path = rules_path
        self.route_version: str = "1.0.0"
        self.rules: List[RoutingRule] = []
        self.load_rules()

    def load_rules(self, custom_path: Optional[str] = None) -> List[RoutingRule]:
        filepath = custom_path or self.rules_path
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Routing rules file not found: {filepath}")

        with open(filepath, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if isinstance(data, dict):
            self.route_version = str(data.get("version", "1.0.0"))
            raw_rules = data.get("rules", [])
        else:
            self.route_version = "1.0.0"
            raw_rules = []

        loaded_rules = []
        for raw in raw_rules:
            rule_id = raw.get("id", "unnamed-rule")
            route_str = raw.get("route", "UNSUPPORTED")
            confidence = float(raw.get("confidence", 0.85))
            try:
                route = Route(route_str)
            except ValueError:
                route = Route.UNSUPPORTED

            conditions = raw.get("conditions") or {}
            loaded_rules.append(
                RoutingRule(id=rule_id, route=route, confidence=confidence, conditions=conditions)
            )

        self.rules = loaded_rules
        return self.rules

    def generate_warnings(self, profile: ExtractedProfile, route: Route) -> List[str]:
        warnings: List[str] = []

        if profile.mismatch:
            warnings.append("Extension/content mismatch detected: declared extension or MIME type does not match sniffed content.")

        if profile.corrupt:
            warnings.append("File flagged corrupt: unable to parse file content.")

        if profile.encrypted:
            warnings.append("PDF flagged encrypted: document is password protected.")

        if profile.native_text_ratio is not None and profile.native_text_ratio < 0.2 and not profile.corrupt and not profile.encrypted:
            warnings.append("Low native-text ratio (< 0.2) detected in PDF.")

        if route == Route.UNSUPPORTED:
            warnings.append(f"No matching routing rule found for detected MIME type '{profile.detected_mime_type}'.")

        return warnings

    def evaluate(self, profile: ExtractedProfile) -> RoutingEvaluationResult:
        matched_rule_obj: Optional[RoutingRule] = None

        for rule in self.rules:
            if rule.matches(profile):
                matched_rule_obj = rule
                break

        if matched_rule_obj:
            if matched_rule_obj.id == "fallback-unsupported" or matched_rule_obj.route == Route.UNSUPPORTED:
                matched_rule_name = "no_match"
                route = Route.UNSUPPORTED
                confidence = 0.0
            else:
                matched_rule_name = matched_rule_obj.id
                route = matched_rule_obj.route
                confidence = matched_rule_obj.confidence
        else:
            matched_rule_name = "no_match"
            route = Route.UNSUPPORTED
            confidence = 0.0

        warnings = self.generate_warnings(profile, route)

        return RoutingEvaluationResult(
            route=route,
            confidence=confidence,
            matched_rule=matched_rule_name,
            route_version=self.route_version,
            warnings=warnings,
        )


default_rule_engine = RuleEngine()
