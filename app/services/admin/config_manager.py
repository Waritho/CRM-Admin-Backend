"""
config_manager.py
=================
Fetches all client configuration sections in a single function call:
  - Module selections + free-text comment
  - Integration selections + config payloads
  - Tentative user / data counts
  - Domain / subdomain config
  - Payment provider selections + credentials

Returns a plain dict whose keys map 1-to-1 with ClientDetailResponse fields
so the orchestrator can **kwargs-unpack them directly.
"""
from sqlalchemy.orm import Session

from app.models.module_master import Module
from app.models.client_modules import ClientModule
from app.models.client_module_comment import ClientModuleComment
from app.models.integrations_master import IntegrationsMaster
from app.models.client_integrations import ClientIntegrations
from app.models.client_tentative_counts import ClientTentativeCounts
from app.models.client_domain_config import ClientDomainConfig
from app.models.client_payment_provider import ClientPaymentProvider
from app.models.payment_provider_master import PaymentProviderMaster
from app.schemas.admin_schemas import (
    ModuleSchema,
    ModuleCommentSchema,
    IntegrationSchema,
    TentativeCountsSchema,
    DomainConfigSchema,
    PaymentProviderSchema,
)


def fetch_config_info(db: Session, client_id: int) -> dict:
    """
    Return a dict with keys:
      modules, module_comment, integrations,
      tentative_counts, domain_config, payment_providers
    """
    # ── Modules ──────────────────────────────────────────────
    module_rows = (
        db.query(Module.name.label("module_name"), ClientModule.is_enabled)
        .join(ClientModule, Module.id == ClientModule.module_id)
        .filter(ClientModule.client_id == client_id)
        .all()
    )
    modules = [
        ModuleSchema(module_name=r.module_name, is_enabled=r.is_enabled)
        for r in module_rows
    ]

    # ── Module comment ────────────────────────────────────────
    mod_comment_row = (
        db.query(ClientModuleComment)
        .filter(ClientModuleComment.client_id == client_id)
        .first()
    )
    module_comment = (
        ModuleCommentSchema.model_validate(mod_comment_row) if mod_comment_row else None
    )

    # ── Integrations ──────────────────────────────────────────
    integration_rows = (
        db.query(
            IntegrationsMaster.name.label("integration_name"),
            ClientIntegrations.is_enabled,
            ClientIntegrations.config,
        )
        .join(ClientIntegrations, IntegrationsMaster.id == ClientIntegrations.integration_id)
        .filter(ClientIntegrations.client_id == client_id)
        .all()
    )
    integrations = [
        IntegrationSchema(
            integration_name=r.integration_name,
            is_enabled=r.is_enabled,
            config=r.config,
        )
        for r in integration_rows
    ]

    # ── Tentative counts ──────────────────────────────────────
    counts_row = (
        db.query(ClientTentativeCounts)
        .filter(ClientTentativeCounts.client_id == client_id)
        .first()
    )
    tentative_counts = (
        TentativeCountsSchema.model_validate(counts_row) if counts_row else None
    )

    # ── Domain config ─────────────────────────────────────────
    domain_row = (
        db.query(ClientDomainConfig)
        .filter(ClientDomainConfig.client_id == client_id)
        .first()
    )
    domain_config = (
        DomainConfigSchema.model_validate(domain_row) if domain_row else None
    )

    # ── Payment providers ─────────────────────────────────────
    payment_rows = (
        db.query(
            ClientPaymentProvider.provider,
            ClientPaymentProvider.is_enabled,
            ClientPaymentProvider.credentials,
            PaymentProviderMaster.display_name,
        )
        .outerjoin(
            PaymentProviderMaster,
            ClientPaymentProvider.provider == PaymentProviderMaster.code,
        )
        .filter(ClientPaymentProvider.client_id == client_id)
        .all()
    )
    payment_providers = [
        PaymentProviderSchema(
            provider=r.provider,
            display_name=r.display_name or r.provider.capitalize(),
            is_enabled=r.is_enabled,
            credentials=r.credentials,
        )
        for r in payment_rows
    ]

    return {
        "modules": modules,
        "module_comment": module_comment,
        "integrations": integrations,
        "tentative_counts": tentative_counts,
        "domain_config": domain_config,
        "payment_providers": payment_providers,
    }
