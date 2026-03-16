"""
client_manager.py
=================
Handles all direct Client & ClientUser operations:
  - Listing / searching clients (paginated)
  - Fetching the shallow "basic info" bundle used by the orchestrator
  - Creating clients and sub-users
  - Toggling submission status / sub-user active status
  - Generating impersonation tokens
"""
from sqlalchemy.orm import Session
from sqlalchemy import or_
import math
from fastapi import HTTPException, status

from app.models.client import Client
from app.models.client_basic_details import ClientBasicDetails
from app.models.poc_details import ClientPOC
from app.models.client_crm_info import ClientCRMInfo
from app.models.client_users import ClientUser
from app.schemas.admin_schemas import (
    ClientListItem,
    ClientListResponse,
    BasicDetailsSchema,
    POCSchema,
    CRMInfoSchema,
    SubUserSchema,
    ImpersonateResponse,
)
from app.utils.auth import create_access_token
from app.config import settings


# ────────────────────────────────────────────────────────────
# Listing
# ────────────────────────────────────────────────────────────

def get_clients(db: Session,search: str = "",page: int = 1,per_page: int = 10,) -> ClientListResponse:
    """Return a paginated list of clients, optionally filtered by search term."""
    query = db.query(
        Client.id,
        Client.email,
        ClientBasicDetails.institution_name,
        Client.is_submitted,
        Client.created_at,
    ).outerjoin(ClientBasicDetails, Client.id == ClientBasicDetails.client_id)

    if search:
        query = query.filter(
            or_(
                Client.email.ilike(f"%{search}%"),
                ClientBasicDetails.institution_name.ilike(f"%{search}%"),
            )
        )

    total = query.count()
    total_pages = max(1, math.ceil(total / per_page))
    offset = (page - 1) * per_page
    rows = query.order_by(Client.created_at.desc()).offset(offset).limit(per_page).all()

    clients = [
        ClientListItem(
            id=row.id,
            email=row.email,
            institution_name=row.institution_name,
            status="Form Submitted" if row.is_submitted else "In Progress",
            created_at=row.created_at,
        )
        for row in rows
    ]
    return ClientListResponse(
        clients=clients,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
    )


# ────────────────────────────────────────────────────────────
# Orchestrator helper – returns a plain dict (no Pydantic) so
# the Client ORM object is available for id / email / created_at
# ────────────────────────────────────────────────────────────

def fetch_basic_info(db: Session, client_id: int) -> dict | None:
    """
    Fetch the core client record plus basic details, POCs, CRM info and
    sub-users.  Returns None when the client does not exist so the
    orchestrator can raise a 404 cleanly.
    """
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client:
        return None

    basic = (
        db.query(ClientBasicDetails)
        .filter(ClientBasicDetails.client_id == client_id)
        .first()
    )
    pocs = db.query(ClientPOC).filter(ClientPOC.client_id == client_id).all()
    crm = (
        db.query(ClientCRMInfo)
        .filter(ClientCRMInfo.client_id == client_id)
        .first()
    )
    sub_users = db.query(ClientUser).filter(ClientUser.client_id == client_id).all()

    return {
        # Keep the raw ORM object so the orchestrator can read .id / .email / .created_at
        "client": client,
        "status_text": "Form Submitted" if client.is_submitted else "In Progress",
        "basic_details": BasicDetailsSchema.model_validate(basic) if basic else None,
        "pocs": [POCSchema.model_validate(p) for p in pocs],
        "crm_info": CRMInfoSchema.model_validate(crm) if crm else None,
        "sub_users": [SubUserSchema.model_validate(u) for u in sub_users],
    }


# ────────────────────────────────────────────────────────────
# Mutations
# ────────────────────────────────────────────────────────────

def toggle_client_submission(db: Session, client_id: int) -> ClientListItem:
    """Flip is_submitted for a client and return the updated summary row.
    
    When the client is LOCKED (is_submitted → True), all sub-users are
    automatically set to read-only (can_write = False) to enforce the
    form lock at the data level.
    """
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client {client_id} not found.",
        )

    client.is_submitted = not client.is_submitted

    # ── Lock cascade: when submitting, force all sub-users to read-only ──
    if client.is_submitted:
        db.query(ClientUser).filter(
            ClientUser.client_id == client_id
        ).update({"can_write": False})

    db.commit()
    db.refresh(client)

    basic = (
        db.query(ClientBasicDetails)
        .filter(ClientBasicDetails.client_id == client_id)
        .first())
    return ClientListItem(
        id=client.id,
        email=client.email,
        institution_name=basic.institution_name if basic else None,
        status="Form Submitted" if client.is_submitted else "In Progress",
        created_at=client.created_at,)


def generate_impersonation_token(db: Session, client_id: int) -> ImpersonateResponse:
    """Create a short-lived JWT that auto-logs the admin into the client app."""
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client {client_id} not found.",)

    token = create_access_token(data={"sub": client.email})
    login_url = f"{settings.CLIENT_APP_URL}/login?token={token}"
    return ImpersonateResponse(token=token, client_app_url=login_url)


def create_client_account(db: Session, email: str) -> ClientListItem:
    """Register a new primary client account."""
    if db.query(Client).filter(Client.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered as a client.",)

    if db.query(ClientUser).filter(ClientUser.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered as a sub-user.",)

    new_client = Client(email=email)
    db.add(new_client)
    db.commit()
    db.refresh(new_client)
    return ClientListItem(
        id=new_client.id,
        email=new_client.email,
        institution_name=None,
        status="In Progress",
        created_at=new_client.created_at,
    )


def create_sub_user_account(db: Session, client_id: int, email: str) -> SubUserSchema:
    """Add a sub-user to an existing client account."""
    if not db.query(Client).filter(Client.id == client_id).first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client {client_id} not found.",)
    
    if db.query(Client).filter(Client.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered as a client.",)

    if db.query(ClientUser).filter(ClientUser.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered as a sub-user.",)

    new_sub_user = ClientUser(client_id=client_id, email=email)
    db.add(new_sub_user)
    db.commit()
    db.refresh(new_sub_user)
    return SubUserSchema.model_validate(new_sub_user)


def toggle_sub_user_status(db: Session,sub_user_id: int,is_active: bool,) -> SubUserSchema:
    """Activate or deactivate a sub-user account."""
    sub_user = db.query(ClientUser).filter(ClientUser.id == sub_user_id).first()
    if not sub_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sub-user {sub_user_id} not found.",)

    sub_user.is_active = is_active
    db.commit()
    db.refresh(sub_user)
    return SubUserSchema.model_validate(sub_user)


def get_client_sub_users(db: Session, client_id: int) -> list[SubUserSchema]:
    """Return all sub-users belonging to a client."""
    rows = db.query(ClientUser).filter(ClientUser.client_id == client_id).all()
    return [SubUserSchema.model_validate(u) for u in rows]


def update_sub_user_permission(db: Session, sub_user_id: int, can_write: bool) -> SubUserSchema:
    """Set the read/write permission of a sub-user.

    If the parent client is locked (is_submitted=True), granting write access
    is blocked — the form must remain read-only until the admin unlocks it.
    """
    sub_user = db.query(ClientUser).filter(ClientUser.id == sub_user_id).first()
    if not sub_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sub-user {sub_user_id} not found.",)

    # Backend guard: cannot grant write access while client is locked
    if can_write:
        client = db.query(Client).filter(Client.id == sub_user.client_id).first()
        if client and client.is_submitted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot grant write access while the client form is locked. Unlock the client first.",
            )

    sub_user.can_write = can_write
    db.commit()
    db.refresh(sub_user)
    return SubUserSchema.model_validate(sub_user)
