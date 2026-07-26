from fastapi import APIRouter, HTTPException, status, Depends
from app.models.profile import ProfileRequest, ProfileResponse
from app.core.repository import FileReferenceRepository, default_repository
from app.services.detection import DetectionService, default_detection_service

router = APIRouter(tags=["profiling"])


def get_repository() -> FileReferenceRepository:
    return default_repository


def get_detection_service() -> DetectionService:
    return default_detection_service


@router.post("/profile", response_model=ProfileResponse)
def profile_file(
    request: ProfileRequest,
    repo: FileReferenceRepository = Depends(get_repository),
    service: DetectionService = Depends(get_detection_service),
) -> ProfileResponse:
    """
    Profile a registered file reference by sniffing its MIME type and verifying it against declared metadata.
    Does NOT accept file bytes directly.
    """
    reference = repo.get(request.reference_id)
    if not reference:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FileReference with reference_id '{request.reference_id}' was not found.",
        )

    try:
        return service.profile_file(reference)
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=Status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
