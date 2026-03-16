from pydantic import BaseModel, EmailStr
from typing import Optional, List, Any
from datetime import datetime


# ─── Login ───────────────────────────────────────────────
class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ─── Client List ─────────────────────────────────────────
class ClientListItem(BaseModel):
    id: int
    email: str
    institution_name: Optional[str] = None
    status: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ClientListResponse(BaseModel):
    clients: List[ClientListItem]
    total: int
    page: int
    per_page: int
    total_pages: int


# ─── Client Detail Sub-Schemas ───────────────────────────
class BasicDetailsSchema(BaseModel):
    institution_name: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    website: Optional[str] = None

    class Config:
        from_attributes = True


class POCSchema(BaseModel):
    id: int
    name: str
    email: str
    mobile: str
    is_primary: bool

    class Config:
        from_attributes = True


class CRMInfoSchema(BaseModel):
    using_crm: bool
    crm_name: Optional[str] = None
    want_data_migration: bool
    previous_crm_name: Optional[str] = None

    class Config:
        from_attributes = True


class ModuleSchema(BaseModel):
    module_name: str
    is_enabled: bool

    class Config:
        from_attributes = True


class ModuleCommentSchema(BaseModel):
    comment: Optional[str] = None

    class Config:
        from_attributes = True


class IntegrationSchema(BaseModel):
    integration_name: str
    is_enabled: bool
    config: Optional[Any] = None

    class Config:
        from_attributes = True


class TentativeCountsSchema(BaseModel):
    lead_intake: int = 0
    application_count: int = 0
    raw_data_count: int = 0
    crm_count: int = 0
    widget_count: int = 0

    class Config:
        from_attributes = True


class DomainConfigSchema(BaseModel):
    main_domain: Optional[str] = None
    subdomain: Optional[str] = None

    class Config:
        from_attributes = True


class PaymentProviderSchema(BaseModel):
    provider: str
    display_name: Optional[str] = None
    is_enabled: bool
    credentials: Optional[Any] = None

    class Config:
        from_attributes = True


class SubStageSchema(BaseModel):
    id: int
    name: str
    position: int
    is_enabled: bool

    class Config:
        from_attributes = True


class StageSchema(BaseModel):
    id: int
    name: str
    position: int
    comment: Optional[str] = None
    is_enabled: bool
    sub_stages: List[SubStageSchema] = []

    class Config:
        from_attributes = True


class TagSchema(BaseModel):
    id: int
    name: str
    is_enabled: bool

    class Config:
        from_attributes = True


class PipelineSchema(BaseModel):
    stages: List[StageSchema] = []
    tags: List[TagSchema] = []


class FormFieldSchema(BaseModel):
    field_key: str
    label: str
    is_enabled: bool

    class Config:
        from_attributes = True


class FormSectionSchema(BaseModel):
    section_name: str
    section_code: str
    is_enabled: bool
    comment_text: Optional[str] = None
    fields: List[FormFieldSchema] = []

    class Config:
        from_attributes = True


class OnboardingDocumentSchema(BaseModel):
    document_name: str
    document_code: Optional[str] = None
    is_mandatory: Optional[bool] = None
    file_url: Optional[str] = None
    uploaded_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MigrationDocumentSchema(BaseModel):
    document_type: str
    file_path: Optional[str] = None
    uploaded_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─── User Generation Schemas ─────────────────────────────
class CreateClientRequest(BaseModel):
    email: EmailStr


class CreateSubUserRequest(BaseModel):
    email: EmailStr


class SubUserSchema(BaseModel):
    id: int
    client_id: int
    email: str
    is_active: bool
    can_write: bool
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ToggleSubUserStatusRequest(BaseModel):
    is_active: bool

class UpdateSubUserPermissionRequest(BaseModel):
    can_write: bool


# ─── Full Client Detail Response ─────────────────────────
class ClientDetailResponse(BaseModel):
    id: int
    email: str
    status: str
    created_at: Optional[datetime] = None

    basic_details: Optional[BasicDetailsSchema] = None
    pocs: List[POCSchema] = []
    crm_info: Optional[CRMInfoSchema] = None
    modules: List[ModuleSchema] = []
    module_comment: Optional[ModuleCommentSchema] = None
    integrations: List[IntegrationSchema] = []
    tentative_counts: Optional[TentativeCountsSchema] = None
    domain_config: Optional[DomainConfigSchema] = None
    payment_providers: List[PaymentProviderSchema] = []
    pipeline: PipelineSchema = PipelineSchema()
    form_sections: List[FormSectionSchema] = []
    onboarding_documents: List[OnboardingDocumentSchema] = []
    migration_documents: List[MigrationDocumentSchema] = []
    sub_users: List[SubUserSchema] = []


# ─── Impersonation Response ──────────────────────────────
class ImpersonateResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    client_app_url: str
