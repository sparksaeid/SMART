"""Versioned risk-disclosure consent endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.auth.dependencies import get_current_user, get_tenant_context
from smart_api.content.risk_disclosure import Disclosure, get_disclosure
from smart_api.deps import get_session
from smart_api.models.consent import Consent
from smart_api.models.user import User
from smart_api.repositories.base import TenantContext
from smart_api.repositories.consents import ConsentRepository

router = APIRouter(prefix="/consent", tags=["consent"])


class ConsentAcceptRequest(BaseModel):
    kind: Literal["risk_disclosure"] = "risk_disclosure"
    version: str = Field(min_length=1, max_length=16)
    language: Literal["fa", "en"]
    text_hash: str = Field(min_length=64, max_length=64)


class ConsentResponse(BaseModel):
    kind: str
    version: str
    language: str
    text: str
    text_hash: str
    accepted: bool
    accepted_at: datetime | None


def _response(disclosure: Disclosure, consent: Consent | None) -> ConsentResponse:
    return ConsentResponse(
        kind=disclosure.kind,
        version=disclosure.version,
        language=disclosure.language,
        text=disclosure.text,
        text_hash=disclosure.text_hash,
        accepted=consent is not None,
        accepted_at=consent.accepted_at if consent is not None else None,
    )


@router.get("", response_model=ConsentResponse)
async def get_consent(
    user: Annotated[User, Depends(get_current_user)],
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
    language: Literal["fa", "en"] | None = None,
) -> ConsentResponse:
    disclosure = get_disclosure(language or user.language)
    consent = await ConsentRepository(session, tenant).get_for_version(
        disclosure.kind,
        disclosure.version,
    )
    return _response(disclosure, consent)


@router.post("", response_model=ConsentResponse)
async def accept_consent(
    payload: ConsentAcceptRequest,
    request: Request,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ConsentResponse:
    disclosure = get_disclosure(payload.language)
    if (
        payload.kind != disclosure.kind
        or payload.version != disclosure.version
        or payload.text_hash != disclosure.text_hash
    ):
        raise AppError(
            ErrorCode.CONFLICT,
            "Consent text changed; refresh and try again",
            status_code=409,
            details={
                "current_version": disclosure.version,
                "current_text_hash": disclosure.text_hash,
            },
        )

    repository = ConsentRepository(session, tenant)
    existing = await repository.get_for_version(disclosure.kind, disclosure.version)
    if existing is not None and existing.text_hash != disclosure.text_hash:
        raise AppError(
            ErrorCode.CONFLICT,
            "Consent text changed; refresh and try again",
            status_code=409,
            details={
                "current_version": disclosure.version,
                "current_text_hash": disclosure.text_hash,
            },
        )

    consent = await repository.accept(
        kind=disclosure.kind,
        version=disclosure.version,
        text_hash=disclosure.text_hash,
        language=disclosure.language,
    )
    await write_audit(
        session,
        actor_id=tenant.user_id,
        action="consent.accepted",
        entity="consent",
        entity_id=str(consent.id),
        diff={"version": disclosure.version, "language": disclosure.language},
        request=request,
    )
    await session.commit()
    return _response(disclosure, consent)
