"""
document_manager.py
===================
Fetches onboarding and CRM-migration documents for a client, then
generates S3 presigned URLs for all files in a single parallel batch
(ThreadPoolExecutor) to avoid sequential AWS round-trips.

Returns a plain dict with keys:
  onboarding_documents, migration_documents
"""
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from app.models.client_onboarding_documents import ClientOnboardingDocument
from app.models.crm_migration_documents import CRMMigrationDocument
from app.models.onboarding_document_master import OnboardingDocumentMaster
from app.models.document_types import DocumentType
from app.utils.s3_handler import generate_presigned_url
from app.schemas.admin_schemas import OnboardingDocumentSchema, MigrationDocumentSchema

_MAX_S3_WORKERS = 10


def fetch_document_info(db: Session, client_id: int) -> dict:
    """
    Return a dict with keys:
      onboarding_documents  list[OnboardingDocumentSchema]
      migration_documents   list[MigrationDocumentSchema]

    All S3 keys are resolved to presigned URLs in a single parallel batch.
    """
    # ── Onboarding docs ───────────────────────────────────────
    onboarding_rows = (
        db.query(
            OnboardingDocumentMaster.name.label("document_name"),
            OnboardingDocumentMaster.code.label("document_code"),
            OnboardingDocumentMaster.is_mandatory,
            ClientOnboardingDocument.file_url,
            ClientOnboardingDocument.uploaded_at,
        )
        .join(
            ClientOnboardingDocument,
            OnboardingDocumentMaster.id == ClientOnboardingDocument.document_id,
        )
        .filter(ClientOnboardingDocument.client_id == client_id)
        .all()
    )

    # ── Migration docs ────────────────────────────────────────
    migration_rows = (
        db.query(
            DocumentType.name.label("document_type"),
            CRMMigrationDocument.file_path,
            CRMMigrationDocument.uploaded_at,
        )
        .join(
            CRMMigrationDocument,
            DocumentType.id == CRMMigrationDocument.document_type_id,
        )
        .filter(CRMMigrationDocument.client_id == client_id)
        .all()
    )

    # ── Batch presign all S3 keys (parallel) ──────────────────
    s3_keys: list[str] = []
    for row in onboarding_rows:
        if row.file_url:
            s3_keys.append(row.file_url)
    for row in migration_rows:
        if row.file_path:
            s3_keys.append(row.file_path)

    presigned: dict[str, str] = {}
    if s3_keys:
        workers = min(len(s3_keys), _MAX_S3_WORKERS)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            urls = list(pool.map(generate_presigned_url, s3_keys))
        presigned = dict(zip(s3_keys, urls))

    # ── Assemble schemas ──────────────────────────────────────
    onboarding_documents = [
        OnboardingDocumentSchema(
            document_name=row.document_name,
            document_code=row.document_code,
            is_mandatory=row.is_mandatory,
            file_url=presigned.get(row.file_url, row.file_url) if row.file_url else None,
            uploaded_at=row.uploaded_at,
        )
        for row in onboarding_rows
    ]

    migration_documents = [
        MigrationDocumentSchema(
            document_type=row.document_type,
            file_path=presigned.get(row.file_path, row.file_path) if row.file_path else None,
            uploaded_at=row.uploaded_at,
        )
        for row in migration_rows
    ]

    return {
        "onboarding_documents": onboarding_documents,
        "migration_documents": migration_documents,
    }
