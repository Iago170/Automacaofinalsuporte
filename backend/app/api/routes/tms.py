"""Rotas de cadastro de TMS e filtro de exclusão (TMS selecionados não são tombados)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, require_roles
from app.domain.enums import UserRole
from app.domain.schemas import TmsCreateOrUpdate, TmsExclusionUpdateRequest, TmsRegistryRead
from app.repositories.database import get_db_session
from app.rules.registry import get_rule_engine
from app.services import tms_service

router = APIRouter(prefix="/api/tms", tags=["TMS e Filtro de Exclusão"])


@router.get("", response_model=list[TmsRegistryRead])
def list_tms(
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> list[TmsRegistryRead]:
    return tms_service.list_tms_with_stats(db)


@router.post("", response_model=TmsRegistryRead)
def upsert_tms(
    payload: TmsCreateOrUpdate,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR)),
    db: Session = Depends(get_db_session),
) -> TmsRegistryRead:
    entry = tms_service.upsert_tms_entry(
        db, payload=payload, actor=auth.user, ip_address=auth.ip_address
    )
    return TmsRegistryRead.model_validate(entry)


@router.patch("/exclusions", response_model=list[str])
def update_tms_exclusions(
    payload: TmsExclusionUpdateRequest,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
) -> list[str]:
    """Atualiza a lista de TMS marcados para NÃO tombar e reavalia a fila imediatamente."""
    return tms_service.update_excluded_tms_and_reevaluate(
        db,
        excluded_names=payload.excluded_tms_names,
        rule_engine=get_rule_engine(),
        actor=auth.user,
        ip_address=auth.ip_address,
    )
