"""
app.services.admin
==================
Domain-driven service layer for the Admin Dashboard.

Package layout:
    client_manager.py   – Client & sub-user CRUD + impersonation
    config_manager.py   – Modules, integrations, payments, domain, counts
    pipeline_manager.py – Lead stages, sub-stages, tags
    form_manager.py     – Form sections + fields
    document_manager.py – Onboarding & migration documents + S3 URLs
    orchestrator.py     – Parallel detail fetch coordinator
"""
