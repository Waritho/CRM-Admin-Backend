from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.utils.auth import create_access_token, get_current_admin
from app.schemas.admin_schemas import (
    LoginRequest,
    LoginResponse,
    ClientListResponse,
    ClientDetailResponse,
    ClientListItem,
    SubUserSchema,
    CreateClientRequest,
    CreateSubUserRequest,
    ToggleSubUserStatusRequest,
    UpdateSubUserPermissionRequest,
    ImpersonateResponse,
)
# Orchestrator (parallel detail fetch)
from app.services.admin.orchestrator import get_client_detail_parallel
# Domain managers (used for simpler CRUD routes)
from app.services.admin import client_manager

router = APIRouter(prefix="/admin", tags=["Admin"])


# ─── 1. Login ────────────────────────────────────────────────────────────────
@router.post("/login", response_model=LoginResponse)
def admin_login(payload: LoginRequest):
    """
    Validate email / password against .env credentials.
    Returns a JWT on success.
    """
    if (
        payload.email != settings.ADMIN_EMAIL
        or payload.password != settings.ADMIN_PASSWORD
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    access_token = create_access_token(data={"sub": payload.email})
    return LoginResponse(access_token=access_token)


# ─── 2. List Clients ──────────────────────────────────────────────────────────
@router.get("/clients", response_model=ClientListResponse)
def list_clients(
    search: str = "",
    page: int = 1,
    per_page: int = 10,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """Return a paginated, optionally-filtered client list.  Requires JWT."""
    return client_manager.get_clients(db, search=search, page=page, per_page=per_page)


# ─── 3. Client Detail (parallel) ─────────────────────────────────────────────
@router.get("/clients/{client_id}", response_model=ClientDetailResponse)
def client_detail(
    client_id: int,
    current_admin: str = Depends(get_current_admin),
):
    """
    Fetch complete client detail — all onboarding sections.
    Uses the parallel orchestrator; no db dependency needed here because
    each worker opens its own session.
    Requires JWT.
    """
    return get_client_detail_parallel(client_id)


# ─── 4. Toggle Submission ─────────────────────────────────────────────────────
@router.patch("/clients/{client_id}/toggle-submission", response_model=ClientListItem)
def toggle_submission(
    client_id: int,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """Lock / unlock client form access."""
    return client_manager.toggle_client_submission(db, client_id)


# ─── 5. Impersonate ───────────────────────────────────────────────────────────
@router.post("/clients/{client_id}/impersonate", response_model=ImpersonateResponse)
def impersonate_client(
    client_id: int,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """Generate an auto-login link for the client app."""
    return client_manager.generate_impersonation_token(db, client_id)


# ─── 6. Create Client ─────────────────────────────────────────────────────────
@router.post("/clients/create", response_model=ClientListItem)
def api_create_client(
    payload: CreateClientRequest,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """Register a brand-new primary client account."""
    return client_manager.create_client_account(db, email=payload.email)


# ─── 7. Create Sub-User ───────────────────────────────────────────────────────
@router.post("/clients/{client_id}/sub-users", response_model=SubUserSchema)
def api_create_sub_user(
    client_id: int,
    payload: CreateSubUserRequest,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """Add a sub-user to an existing client account."""
    return client_manager.create_sub_user_account(
        db, client_id=client_id, email=payload.email
    )


# ─── 8. Toggle Sub-User Status ────────────────────────────────────────────────
@router.patch("/sub-users/{sub_user_id}/status", response_model=SubUserSchema)
def api_toggle_sub_user_status(
    sub_user_id: int,
    payload: ToggleSubUserStatusRequest,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """Activate or deactivate a sub-user."""
    return client_manager.toggle_sub_user_status(
        db, sub_user_id=sub_user_id, is_active=payload.is_active
    )


# ─── 9. List Sub-Users ────────────────────────────────────────────────────────
@router.get("/clients/{client_id}/sub-users", response_model=List[SubUserSchema])
def api_get_sub_users(
    client_id: int,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """Return all sub-users for a specific client."""
    return client_manager.get_client_sub_users(db, client_id=client_id)


# ─── 10. Update Sub-User Permission ──────────────────────────────────────────
@router.patch("/sub-users/{sub_user_id}/permission", response_model=SubUserSchema)
def api_update_sub_user_permission(
    sub_user_id: int,
    payload: UpdateSubUserPermissionRequest,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    """
    Set a sub-user's read/write permission.
    Blocked if the parent client is locked (is_submitted=True).
    """
    return client_manager.update_sub_user_permission(
        db, sub_user_id=sub_user_id, can_write=payload.can_write
    )
