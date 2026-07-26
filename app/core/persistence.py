import json
import sqlite3
from datetime import datetime, timezone
from typing import Optional, List
from app.models.decision import DecisionRecord
from app.models.route import Route


class DecisionRepository:
    """
    SQLite persistence repository for storing and querying routing decisions.
    """

    def __init__(self, db_path: str = "decisions.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reference_id TEXT NOT NULL,
                    route TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    matched_rule TEXT NOT NULL,
                    route_version TEXT NOT NULL,
                    warnings TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_decision(
        self,
        reference_id: str,
        route: Route,
        confidence: float,
        matched_rule: str,
        route_version: str,
        warnings: List[str],
    ) -> DecisionRecord:
        now_iso = datetime.now(timezone.utc).isoformat()
        warnings_json = json.dumps(warnings)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO decisions (reference_id, route, confidence, matched_rule, route_version, warnings, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reference_id,
                    route.value,
                    confidence,
                    matched_rule,
                    route_version,
                    warnings_json,
                    now_iso,
                ),
            )
            conn.commit()
            decision_id = cursor.lastrowid

        return DecisionRecord(
            id=decision_id,
            reference_id=reference_id,
            route=route,
            confidence=confidence,
            matched_rule=matched_rule,
            route_version=route_version,
            warnings=warnings,
            timestamp=now_iso,
        )

    def get_latest_decision(self, reference_id: str) -> Optional[DecisionRecord]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, reference_id, route, confidence, matched_rule, route_version, warnings, timestamp
                FROM decisions
                WHERE reference_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (reference_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None

            try:
                warnings = json.loads(row["warnings"])
            except Exception:
                warnings = []

            return DecisionRecord(
                id=row["id"],
                reference_id=row["reference_id"],
                route=Route(row["route"]),
                confidence=float(row["confidence"]),
                matched_rule=row["matched_rule"],
                route_version=row["route_version"],
                warnings=warnings,
                timestamp=row["timestamp"],
            )


default_decision_repository = DecisionRepository()
