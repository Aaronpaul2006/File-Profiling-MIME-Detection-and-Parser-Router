from dataclasses import dataclass
from typing import Dict, Any, List, Optional
import os
import yaml
from app.models.route import Route
from app.models.profile import ProfileResponse


@dataclass
class RoutingRule:
    id: str
    route: Route
    conditions: Dict[str, Any]

    def matches(self, profile: ProfileResponse) -> bool:
        c = self.conditions

        if "corrupt" in c and profile.corrupt != c["corrupt"]:
            return False

        if "encrypted" in c and profile.encrypted != c["encrypted"]:
            return False

        if "mismatch" in c and profile.mismatch != c["mismatch"]:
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
    matched_rule_id: str


class RuleEngine:
    """
    Declarative YAML-based routing rule engine.
    Evaluates rules sequentially and returns the first matching route.
    """

    def __init__(self, rules_path: str = "rules/routing_rules.yaml"):
        self.rules_path = rules_path
        self.rules: List[RoutingRule] = []
        self.load_rules()

    def load_rules(self, custom_path: Optional[str] = None) -> List[RoutingRule]:
        filepath = custom_path or self.rules_path
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Routing rules file not found: {filepath}")

        with open(filepath, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        raw_rules = data.get("rules", []) if isinstance(data, dict) else []
        loaded_rules = []
        for raw in raw_rules:
            rule_id = raw.get("id", "unnamed-rule")
            route_str = raw.get("route", "UNSUPPORTED")
            try:
                route = Route(route_str)
            except ValueError:
                route = Route.UNSUPPORTED

            conditions = raw.get("conditions") or {}
            loaded_rules.append(RoutingRule(id=rule_id, route=route, conditions=conditions))

        self.rules = loaded_rules
        return self.rules

    def evaluate(self, profile: ProfileResponse) -> RoutingEvaluationResult:
        for rule in self.rules:
            if rule.matches(profile):
                return RoutingEvaluationResult(route=rule.route, matched_rule_id=rule.id)

        # Default safety fallback per security requirement
        return RoutingEvaluationResult(route=Route.UNSUPPORTED, matched_rule_id="default-unsupported-fallback")


default_rule_engine = RuleEngine()
