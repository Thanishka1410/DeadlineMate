"""Document upload (PDF/Image OCR) and Android Share Intent endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_document_service
from app.models.task import TaskSource
from app.schemas.extraction_schema import ExtractionResponse
from app.services.document_service import DocumentService

router = APIRouter(prefix="/api/v1/documents", tags=["Documents & OCR"])


class SharedTextRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=20000)
    source: TaskSource = Field(default=TaskSource.WHATSAPP_SHARE)
    source_reference: Optional[str] = Field(default=None, max_length=500)
    timezone: str = Field(default="Asia/Kolkata")
    auto_save: bool = Field(default=True)


class DocumentExtractionResponse(BaseModel):
    filename: str
    file_type: str
    page_count: int
    ocr_engine: str
    used_mock_ocr: bool
    is_academic: bool
    extracted_text: str
    extraction: Optional[ExtractionResponse] = None


@router.get("/status")
def document_pipeline_status() -> dict:
    return {
        "phase": 3,
        "status": "active",
        "capabilities": ["pymupdf_pdf_extraction", "image_ocr", "android_share_intent"],
    }


@router.post("/extract", response_model=DocumentExtractionResponse)
async def extract_document(
    file: UploadFile = File(...),
    timezone: str = Form(default="Asia/Kolkata"),
    auto_save: bool = Form(default=True),
    service: DocumentService = Depends(get_document_service),
) -> DocumentExtractionResponse:
    """Extract text from uploaded PDF (PyMuPDF) or image (OCR) and detect academic tasks."""
    content_bytes = await file.read()
    try:
        result = service.process_uploaded_document(
            filename=file.filename,
            content_bytes=content_bytes,
            content_type=file.content_type,
            timezone=timezone,
            auto_save=auto_save,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return DocumentExtractionResponse(
        filename=result.filename,
        file_type=result.file_type,
        page_count=result.page_count,
        ocr_engine=result.ocr_engine,
        used_mock_ocr=result.used_mock_ocr,
        is_academic=result.is_academic,
        extracted_text=result.extracted_text,
        extraction=result.extraction,
    )


@router.post("/share-text", response_model=ExtractionResponse)
def process_shared_text(
    payload: SharedTextRequest,
    service: DocumentService = Depends(get_document_service),
) -> ExtractionResponse:
    """Process text shared via Android Share Intent (e.g., WhatsApp message or ML Kit OCR)."""
    return service.process_shared_text(
        text=payload.text,
        source=payload.source,
        source_reference=payload.source_reference,
        timezone=payload.timezone,
        auto_save=payload.auto_save,
    )


@router.post("/ocr-text", response_model=ExtractionResponse)
def process_device_ocr_text(
    payload: SharedTextRequest,
    service: DocumentService = Depends(get_document_service),
) -> ExtractionResponse:
    """Process text recognized on-device by Google ML Kit OCR."""
    return service.process_shared_text(
        text=payload.text,
        source=TaskSource.IMAGE_OCR,
        source_reference=payload.source_reference or "mlkit://on-device-ocr",
        timezone=payload.timezone,
        auto_save=payload.auto_save,
    )
