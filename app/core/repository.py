from typing import Optional, Protocol, Dict
from app.models.file_reference import FileReference


# Stand-in repository for local development/testing. Real integration with
# the upstream ingestion component is deferred until that component's spec is available.
class FileReferenceRepository(Protocol):
    def get(self, reference_id: str) -> Optional[FileReference]:
        """Retrieve a registered file reference by ID."""
        ...


class InMemoryFileReferenceRepository:
    """
    In-memory concrete implementation of FileReferenceRepository for development and testing.
    
    Stand-in repository abstraction: Real integration with the upstream ingestion component
    is deferred until that component's spec is available.
    """

    def __init__(self, initial_references: Optional[Dict[str, FileReference]] = None):
        self._store: Dict[str, FileReference] = initial_references or {}

    def get(self, reference_id: str) -> Optional[FileReference]:
        return self._store.get(reference_id)

    def save(self, reference: FileReference) -> None:
        self._store[reference.reference_id] = reference


# Global repository instance for single-node / local execution
default_repository = InMemoryFileReferenceRepository()
