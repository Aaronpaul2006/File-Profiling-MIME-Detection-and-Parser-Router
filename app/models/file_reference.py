from typing import Optional
from pydantic import BaseModel


class FileReference(BaseModel):
    """
    Represents an already-registered file reference.
    
    Note: Real integration with the upstream ingestion component is deferred
    until that component's specification is available.
    """
    reference_id: str
    storage_path: str
    declared_mime_type: Optional[str] = None
    declared_extension: Optional[str] = None
    original_filename: Optional[str] = None
