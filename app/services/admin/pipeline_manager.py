"""
pipeline_manager.py
===================
Fetches the full pipeline configuration for a client in two queries
(batch approach – no N+1):
  1. All lead stages for the client
  2. All lead sub-stages for the client (grouped in Python by stage_id)
  3. All lead tags for the client
"""
from collections import defaultdict

from sqlalchemy.orm import Session

from app.models.client_pipeline import ClientLeadStage, ClientLeadSubStage, ClientLeadTag
from app.schemas.admin_schemas import PipelineSchema, StageSchema, SubStageSchema, TagSchema


def fetch_pipeline_info(db: Session, client_id: int) -> PipelineSchema:
    """
    Return a fully-populated PipelineSchema for the given client.
    Avoids N+1 by fetching all sub-stages in one query and grouping
    them in memory by stage_id.
    """
    # ── Stages ────────────────────────────────────────────────
    stages = (
        db.query(ClientLeadStage)
        .filter(ClientLeadStage.client_id == client_id)
        .order_by(ClientLeadStage.position)
        .all()
    )

    # ── Sub-stages (single batch query) ──────────────────────
    all_sub_stages = (
        db.query(ClientLeadSubStage)
        .filter(ClientLeadSubStage.client_id == client_id)
        .order_by(ClientLeadSubStage.position)
        .all()
    )
    subs_by_stage: dict[int, list] = defaultdict(list)
    for sub in all_sub_stages:
        subs_by_stage[sub.stage_id].append(sub)

    # ── Assemble stages ───────────────────────────────────────
    stages_schema = [
        StageSchema(
            id=stage.id,
            name=stage.name,
            position=stage.position,
            comment=stage.comment,
            is_enabled=stage.is_enabled,
            sub_stages=[
                SubStageSchema(
                    id=s.id,
                    name=s.name,
                    position=s.position,
                    is_enabled=s.is_enabled,
                )
                for s in subs_by_stage.get(stage.id, [])
            ],
        )
        for stage in stages
    ]

    # ── Tags ──────────────────────────────────────────────────
    tags = (
        db.query(ClientLeadTag)
        .filter(ClientLeadTag.client_id == client_id)
        .all()
    )
    tags_schema = [
        TagSchema(id=t.id, name=t.name, is_enabled=t.is_enabled) for t in tags
    ]

    return PipelineSchema(stages=stages_schema, tags=tags_schema)
