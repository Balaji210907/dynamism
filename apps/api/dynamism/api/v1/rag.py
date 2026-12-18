"""Local RAG endpoints: index source chunks and run permission-filtered hybrid search."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...api.deps import db_session, policy
from ...services.rag import service as rag
from ...services.security.policy import Action, PolicyEnforcer

router = APIRouter(tags=["rag"], prefix="/rag")


class IndexRequest(BaseModel):
    project_id: str = Field(min_length=3, max_length=40)
    task_id: str | None = Field(default=None, max_length=40)
    embed: bool = True


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    project_id: str | None = Field(default=None, max_length=40)
    task_id: str | None = Field(default=None, max_length=40)
    scopes: list[Literal["source", "project", "product"]] = Field(
        default_factory=lambda: ["source", "project"], max_length=3
    )
    top_k: int = Field(default=8, ge=1, le=50)
    rerank: bool = True


class EvaluationCase(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    expected_keywords: list[str] = Field(min_length=1, max_length=30)


class EvaluateRequest(BaseModel):
    project_id: str = Field(min_length=3, max_length=40)
    task_id: str | None = Field(default=None, max_length=40)
    scopes: list[Literal["source", "project", "product"]] = Field(
        default_factory=lambda: ["source", "project"], max_length=3
    )
    cases: list[EvaluationCase] = Field(min_length=1, max_length=50)
    top_k: int = Field(default=5, ge=1, le=20)
    rerank: bool = True


@router.post("/index")
def index_sources(
    body: IndexRequest,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    return rag.index_sources(
        session,
        project_id=body.project_id,
        task_id=body.task_id,
        enforcer=enforcer,
        embed=body.embed,
    )


@router.post("/search")
def search(
    body: SearchRequest,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    return rag.search(
        session,
        query=body.query,
        enforcer=enforcer,
        project_id=body.project_id,
        task_id=body.task_id,
        scopes=list(body.scopes),
        top_k=body.top_k,
        rerank=body.rerank,
    )


@router.post("/evaluate")
def evaluate(
    body: EvaluateRequest,
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    return rag.evaluate(
        session,
        project_id=body.project_id,
        task_id=body.task_id,
        cases=[case.model_dump() for case in body.cases],
        enforcer=enforcer,
        scopes=list(body.scopes),
        top_k=body.top_k,
        rerank=body.rerank,
    )


@router.get("/status")
def rag_status(
    project_id: str = Query(min_length=3, max_length=40),
    session: Session = Depends(db_session),
    enforcer: PolicyEnforcer = Depends(policy),
) -> dict[str, object]:
    return rag.status(session, project_id=project_id, enforcer=enforcer)
