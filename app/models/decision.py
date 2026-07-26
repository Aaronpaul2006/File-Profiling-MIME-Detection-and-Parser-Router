from typing import List, Optional
from pydantic import BaseModel, Field
from app.models.route import Route


class DecisionRecord(BaseModel):
    id: Optional[int] = None
    reference_id: str
    route: Route
    confidence: float
    matched_rule: str
    route_version: str
    warnings: List[str] = Field(default_factory=list)
    timestamp: str
