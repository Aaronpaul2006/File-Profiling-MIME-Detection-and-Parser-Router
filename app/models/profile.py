from typing import List, Optional
from pydantic import BaseModel, Field
from app.models.route import Route


class ProfileRequest(BaseModel):
    reference_id: str


class ExtractedProfile(BaseModel):
    reference_id: str
    detected_mime_type: str
    declared_mime_type: Optional[str] = None
    declared_extension: Optional[str] = None
    mismatch: bool
    page_count: Optional[int] = None
    encrypted: Optional[bool] = None
    corrupt: bool = False
    language_candidates: List[str] = Field(default_factory=list)
    native_text_ratio: Optional[float] = None
    image_only_page_ratio: Optional[float] = None


class ProfileResponse(BaseModel):
    reference_id: str
    route: Route
    confidence: float
    matched_rule: str
    route_version: str
    warnings: List[str] = Field(default_factory=list)
    profile: ExtractedProfile
