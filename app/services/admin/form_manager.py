"""
form_manager.py
===============
Fetches the client's form-builder configuration in two queries
(batch approach no N+1):
  1. All ClientFormSections joined with the FormSection master
  2. All ClientFormFields joined with the FormFieldMaster (grouped in Python
     by section_id so no per-section query is needed)
"""
from collections import defaultdict

from sqlalchemy.orm import Session

from app.models.client_form_builder import (
    FormSection,
    FormFieldMaster,
    ClientFormSection,
    ClientFormField,
)
from app.schemas.admin_schemas import FormSectionSchema, FormFieldSchema


def fetch_form_info(db: Session, client_id: int) -> list[FormSectionSchema]:
    """
    Return an ordered list of FormSectionSchema objects, each containing
    its enabled fields.  Uses a single query per resource (2 queries total)
    to avoid N+1 issues.
    """
    # ── Sections ──────────────────────────────────────────────
    section_rows = (
        db.query(
            FormSection.id.label("section_id"),
            FormSection.name.label("section_name"),
            FormSection.code.label("section_code"),
            ClientFormSection.is_enabled,
            ClientFormSection.comment_text,
        )
        .join(ClientFormSection, FormSection.id == ClientFormSection.section_id)
        .filter(ClientFormSection.client_id == client_id)
        .order_by(FormSection.default_sort_order)
        .all()
    )

    # ── Fields (batch, one query) ─────────────────────────────
    field_rows = (
        db.query(
            FormFieldMaster.field_key,
            FormFieldMaster.label,
            FormFieldMaster.section_id,
            ClientFormField.is_enabled,
        )
        .join(ClientFormField, FormFieldMaster.id == ClientFormField.field_id)
        .filter(ClientFormField.client_id == client_id)
        .order_by(FormFieldMaster.default_sort_order)
        .all()
    )

    fields_by_section: dict[int, list] = defaultdict(list)
    for f in field_rows:
        fields_by_section[f.section_id].append(f)

    # ── Assemble ──────────────────────────────────────────────
    return [
        FormSectionSchema(
            section_name=sec.section_name,
            section_code=sec.section_code,
            is_enabled=sec.is_enabled,
            comment_text=sec.comment_text,
            fields=[
                FormFieldSchema(
                    field_key=f.field_key,
                    label=f.label,
                    is_enabled=f.is_enabled,
                )
                for f in fields_by_section.get(sec.section_id, [])
            ],
        )
        for sec in section_rows
    ]
