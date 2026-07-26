from fastapi import APIRouter, HTTPException, status, Depends
from app.models.profile import ProfileRequest, ProfileResponse
from app.models.decision import DecisionRecord
from app.core.repository import FileReferenceRepository, default_repository
from app.core.persistence import DecisionRepository, default_decision_repository
from app.services.detection import DetectionService, default_detection_service

router = APIRouter(tags=["profiling"])


def get_repository() -> FileReferenceRepository:
    return default_repository


def get_detection_service() -> DetectionService:
    return default_detection_service


def get_decision_repository() -> DecisionRepository:
    return default_decision_repository


@router.post("/profile", response_model=ProfileResponse)
def profile_file(
    request: ProfileRequest,
    repo: FileReferenceRepository = Depends(get_repository),
    service: DetectionService = Depends(get_detection_service),
) -> ProfileResponse:
    """
    Profile a registered file reference by sniffing its MIME type, verifying metadata,
    sampling PDF content, evaluating YAML routing rules, and persisting the decision.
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
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.get("/decisions/{reference_id}", response_model=DecisionRecord)
def get_decision(
    reference_id: str,
    decision_repo: DecisionRepository = Depends(get_decision_repository),
) -> DecisionRecord:
    """
    Retrieve the most recent persisted routing decision for a given reference_id.
    """
    decision = decision_repo.get_latest_decision(reference_id)
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No routing decision found for reference_id '{reference_id}'.",
        )
    return decision
