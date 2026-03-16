"""
orchestrator.py
===============
Parallel coordinator for the Client Detail endpoint.

Problem this solves
-------------------
The old admin_service.get_client_detail() made 15+ sequential DB calls that
collectively added up to 200-400 ms of pure latency.  The new approach runs
five independent domain fetchers in parallel threads, each with its own
session, so the total wall-clock time collapses to roughly the slowest of the
five (plus thread-pool overhead).

Architecture
------------
  admin_router → get_client_detail_parallel(client_id)
                   │
                   ├─ Thread 1 → client_manager.fetch_basic_info
                   ├─ Thread 2 → pipeline_manager.fetch_pipeline_info
                   ├─ Thread 3 → form_manager.fetch_form_info
                   ├─ Thread 4 → config_manager.fetch_config_info
                   └─ Thread 5 → document_manager.fetch_document_info
                   │
                   └─ Aggregate → ClientDetailResponse

Session safety
--------------
SQLAlchemy sessions are NOT thread-safe.  Each worker receives its own
freshly-created session that it closes in a finally-block before returning.
"""
from concurrent.futures import ThreadPoolExecutor, Future
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.schemas.admin_schemas import ClientDetailResponse

from app.services.admin.client_manager import fetch_basic_info
from app.services.admin.pipeline_manager import fetch_pipeline_info
from app.services.admin.form_manager import fetch_form_info
from app.services.admin.config_manager import fetch_config_info
from app.services.admin.document_manager import fetch_document_info

# Number of parallel worker threads – one per domain fetcher
_WORKER_COUNT = 5


def _run_in_session(func, client_id: int):
    """
    Open a fresh SQLAlchemy session, call func(db, client_id), close the
    session in a finally-block, and return the result.

    Using try/finally (not 'with') because plain sessionmaker() sessions
    are not guaranteed to be context-managers in all SQLAlchemy versions.
    """
    db: Session = SessionLocal()
    try:
        return func(db, client_id)
    finally:
        db.close()


def get_client_detail_parallel(client_id: int) -> ClientDetailResponse:
    """
    Fetch all client detail sections in parallel and assemble the response.

    Raises HTTP 404 if the client does not exist.
    Any exception raised inside a worker thread is re-raised here so FastAPI
    can return the correct HTTP status code to the caller.
    """
    with ThreadPoolExecutor(max_workers=_WORKER_COUNT) as pool:
        future_basic: Future = pool.submit(_run_in_session, fetch_basic_info, client_id)
        future_pipeline: Future = pool.submit(_run_in_session, fetch_pipeline_info, client_id)
        future_form: Future = pool.submit(_run_in_session, fetch_form_info, client_id)
        future_config: Future = pool.submit(_run_in_session, fetch_config_info, client_id)
        future_docs: Future = pool.submit(_run_in_session, fetch_document_info, client_id)

        # .result() re-raises any exception from the worker thread
        basic_data = future_basic.result()
        pipeline_data = future_pipeline.result()
        form_data = future_form.result()
        config_data = future_config.result()
        doc_data = future_docs.result()

    # client not found → basic_data is None (fetch_basic_info returns None)
    if not basic_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client with id {client_id} not found.",
        )

    client = basic_data["client"]

    return ClientDetailResponse(
        id=client.id,
        email=client.email,
        status=basic_data["status_text"],
        created_at=client.created_at,
        # ── basic info ────────────────────────────────────────
        basic_details=basic_data["basic_details"],
        pocs=basic_data["pocs"],
        crm_info=basic_data["crm_info"],
        sub_users=basic_data["sub_users"],
        # ── domain sections (each fetcher's own thread) ───────
        pipeline=pipeline_data,
        form_sections=form_data,
        # ── config dict – unpack directly (keys match schema) ─
        **config_data,
        # ── documents dict – unpack directly ──────────────────
        **doc_data,
    )
