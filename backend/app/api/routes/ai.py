"""AI extraction and confidence-based task review endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_extraction_service
from app.schemas.extraction_schema import (
    ExtractionRequest,
    ExtractionResponse,
    ExtractionReviewResponse,
    ReviewConfirmRequest,
)
from app.schemas.task_schema import TaskResponse
from app.services.extraction_service import ExtractionService

router = APIRouter(prefix="/api/v1/ai", tags=["AI Extraction"])


@router.post("/extract", response_model=ExtractionResponse)
def extract_tasks(
    payload: ExtractionRequest,
    service: ExtractionService = Depends(get_extraction_service),
) -> ExtractionResponse:
    """Analyze announcement text, parse deadlines, calibrate confidence, and route tasks."""
    return service.extract_and_process(payload)


@router.get("/reviews", response_model=List[ExtractionReviewResponse])
def list_pending_reviews(
    service: ExtractionService = Depends(get_extraction_service),
) -> List[ExtractionReviewResponse]:
    """List medium/low confidence extracted tasks awaiting user review or deadline input."""
    return service.list_pending_reviews()


@router.post("/reviews/{review_id}/confirm", response_model=TaskResponse)
def confirm_review(
    review_id: str,
    edits: ReviewConfirmRequest,
    service: ExtractionService = Depends(get_extraction_service),
) -> TaskResponse:
    """Approve (with optional user edits) a review candidate into the main tasks table."""
    created = service.confirm_review(review_id, edits)
    if not created:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pending review '{review_id}' not found.",
        )
    return created


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_review(
    review_id: str,
    service: ExtractionService = Depends(get_extraction_service),
) -> None:
    """Dismiss a review candidate without creating a task."""
    if not service.dismiss_review(review_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Review '{review_id}' not found.",
        )
