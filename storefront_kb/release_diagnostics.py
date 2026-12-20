from __future__ import annotations

from fastapi import FastAPI, HTTPException
from openai import APIError, APIStatusError
from pydantic import BaseModel, Field

from .infrai_gateway import InfraiError, InfraiGateway
from .release_policy import decide_release


class BuildEvent(BaseModel):
    storefront: str = Field(min_length=1)
    release_id: str = Field(min_length=1)
    summary: str = Field(min_length=8)
    failing_step: str = Field(min_length=1)


class ReleaseDiagnostic(BaseModel):
    release_id: str
    action: str
    diagnostic: str
    source_id: str | None


app = FastAPI(title="Storefront release diagnostics")


@app.post("/diagnose/build", response_model=ReleaseDiagnostic)
def diagnose_build(event: BuildEvent) -> ReleaseDiagnostic:
    query = (
        f"Storefront: {event.storefront}. Release: {event.release_id}. "
        f"Build event: {event.summary}. Failing step: {event.failing_step}."
    )
    try:
        matches = InfraiGateway().diagnose(query)
    except InfraiError as exc:
        caller_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(
            status_code=caller_status,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except APIError as exc:
        caller_status = (
            exc.status_code
            if isinstance(exc, APIStatusError) and 400 <= exc.status_code < 500
            else 502
        )
        raise HTTPException(
            status_code=caller_status,
            detail={"code": exc.code or "embedding_error", "message": str(exc)},
        ) from exc
    decision = decide_release(event.release_id, matches)
    return ReleaseDiagnostic(
        release_id=decision.release_id,
        action=decision.action,
        diagnostic=decision.diagnostic,
        source_id=decision.source_id,
    )
