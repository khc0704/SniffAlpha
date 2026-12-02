"""Report engine: snapshot -> staged skills (parallel per stage) -> report-writer -> validation.

Runs as a background asyncio task with its own DB session; step status is committed as it
changes so the frontend can poll ``GET /api/reports/{id}``.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import SessionLocal
from ..llm.loader import Agent, LlmConfigError, LlmLibrary, Skill
from ..llm.prompt import FALLBACK_WRITER_BODY, build_user_prompt, filter_evidence
from ..llm.providers import LlmRequest, MockProvider, Provider, ProviderError
from ..llm.schemas import ReportOutput, SkillOutput, strict_json_schema
from ..llm.validator import validate_report
from ..models import LlmCall, Report, ReportFeedback, Snapshot, User
from ..timeutil import iso, utcnow
from .snapshot import create_snapshot

log = logging.getLogger("sniffalpha.reports")

AGENT_FOR_TYPE = {"coin_deep_dive": "coin-deep-dive", "daily_brief": "daily-brief"}
_tasks: set[asyncio.Task] = set()

SKILL_SCHEMA = strict_json_schema(SkillOutput)
REPORT_SCHEMA = strict_json_schema(ReportOutput)


def library() -> LlmLibrary:
    return LlmLibrary(get_settings().llm_path)


def _step(name: str, kind: str) -> dict[str, Any]:
    return {"name": name, "kind": kind, "status": "pending", "started_at": None, "finished_at": None, "error": None}


def initial_steps(agent: Agent | None) -> list[dict[str, Any]]:
    steps = [_step("snapshot", "snapshot")]
    if agent is not None:
        for st in agent.stages:
            for s in st.skills:
                steps.append(_step(s, "synthesis" if st.kind == "synthesis" else "skill"))
    if agent is None or agent.synthesis_skill is None:
        steps.append(_step("report-writer", "synthesis"))
    steps.append(_step("validation", "validation"))
    return steps


def resolve_report_provider(db: Session, user: User, requested: str | None) -> Provider:
    if requested == "mock":
        return MockProvider()
    try:
        from ..llm.keys import resolve_provider
    except ImportError:
        if requested:
            raise ProviderError(f"{requested} 供應商尚未就緒") from None
        return MockProvider()
    if requested:
        try:
            return resolve_provider(db, user, provider=requested)
        except TypeError:
            pass
    return resolve_provider(db, user)


def start_report(report_id: int, provider: Provider, lib: LlmLibrary | None = None) -> asyncio.Task:
    task = asyncio.create_task(run_report(report_id, provider, lib or library()))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return task


def recover_interrupted_reports() -> None:
    with SessionLocal() as db:
        rows = db.scalars(select(Report).where(Report.status.in_(["queued", "running"]))).all()
        for r in rows:
            r.status = "failed"
            r.error = "伺服器重新啟動，報告中斷，請重新產生"
            r.completed_at = utcnow()
        if rows:
            db.commit()


class _Runner:
    def __init__(self, db: Session, report: Report, provider: Provider, lib: LlmLibrary) -> None:
        self.db = db
        self.report = report
        self.provider = provider
        self.lib = lib
        self.outputs: dict[str, dict[str, Any]] = {}
        self.base_prompt = lib.base_prompt()
        self.evidence: list[dict[str, Any]] = []
        self.ctx: dict[str, Any] = {}

    # ------------------------------------------------------------ helpers
    def set_step(self, name: str, **fields: Any) -> None:
        steps = [dict(s) for s in self.report.steps or []]
        for s in steps:
            if s["name"] == name:
                s.update(fields)
        self.report.steps = steps
        self.db.commit()

    def start(self, name: str) -> None:
        self.set_step(name, status="running", started_at=iso(utcnow()))

    def finish(self, name: str, status: str = "ok", error: str | None = None) -> None:
        self.set_step(name, status=status, finished_at=iso(utcnow()), error=error)

    def record_call(self, step: str, req: LlmRequest, text: str | None, status: str, error: str | None,
                    in_tok: int | None, out_tok: int | None, latency_ms: int, model: str) -> None:
        self.db.add(
            LlmCall(
                report_id=self.report.id,
                step=step,
                provider=self.provider.name,
                model=model,
                input={"system": req.system, "user": req.user, "schema": req.schema_name},
                output=text,
                status=status,
                error=error,
                input_tokens=in_tok,
                output_tokens=out_tok,
                latency_ms=latency_ms,
            )
        )
        self.db.commit()

    async def call(self, step: str, req: LlmRequest, model_cls: type) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            res = await self.provider.generate(req)
            data = model_cls.model_validate(res.data).model_dump()
        except ValidationError as exc:
            latency = int((time.perf_counter() - started) * 1000)
            msg = f"輸出不符合 {req.schema_name} schema：{exc.errors()[0].get('msg') if exc.errors() else exc}"
            self.record_call(step, req, None, "error", msg, None, None, latency, self.provider.model)
            raise ProviderError(msg) from exc
        except ProviderError as exc:
            latency = int((time.perf_counter() - started) * 1000)
            self.record_call(step, req, None, "error", str(exc), None, None, latency, self.provider.model)
            raise
        except Exception as exc:
            latency = int((time.perf_counter() - started) * 1000)
            msg = f"{type(exc).__name__}: {str(exc)[:200]}"
            self.record_call(step, req, None, "error", msg, None, None, latency, self.provider.model)
            raise ProviderError(msg) from exc
        latency = int((time.perf_counter() - started) * 1000)
        self.record_call(step, req, res.text, "ok", None, res.input_tokens, res.output_tokens, latency, res.model)
        return data

    # ------------------------------------------------------------ steps
    async def run_skill(self, name: str) -> None:
        try:
            skill = self.lib.skill(name)
        except LlmConfigError as exc:
            self.finish(name, "error", str(exc))
            return
        if skill is None:
            self.finish(name, "skipped", "找不到 SKILL.md")
            return
        self.start(name)
        self._version(skill)
        req = self.request(skill, SKILL_SCHEMA, "SkillOutput")
        try:
            data = await self.call(name, req, SkillOutput)
        except ProviderError as exc:
            self.finish(name, "error", str(exc)[:500])
            return
        data["skill"] = name
        self.outputs[name] = data
        self.report.skill_outputs = dict(self.outputs)
        self.finish(name, "ok")

    def _version(self, skill: Skill) -> None:
        versions = dict(self.report.skill_versions or {})
        versions[skill.name] = skill.version
        self.report.skill_versions = versions

    def request(self, skill: Skill, schema: dict[str, Any], schema_name: str) -> LlmRequest:
        evidence = filter_evidence(self.evidence, skill.evidence_groups)
        upstream: dict[str, Any] | None = None
        if skill.inputs_from_skills:
            upstream = {n: self.outputs[n] for n in skill.inputs_from_skills if n in self.outputs}
        elif schema_name == "ReportOutput":
            upstream = dict(self.outputs)
        user = build_user_prompt(skill.body, self.ctx, evidence, upstream, schema_name)
        return LlmRequest(
            step=skill.name,
            system=self.base_prompt,
            user=user,
            schema_name=schema_name,
            schema=schema,
            context={**self.ctx, "skill": skill.name, "evidence": evidence, "all_evidence": self.evidence,
                     "upstream": upstream or {}},
        )

    async def run(self, agent: Agent) -> None:
        r = self.report
        # snapshot
        self.start("snapshot")
        scope = agent.scope if agent.scope in ("coin", "market") else ("coin" if r.symbol else "market")
        base = r.symbol[:-4] if r.symbol and r.symbol.endswith("USDT") else r.symbol
        snap = await create_snapshot(self.db, scope, r.symbol, base, r.created_by_id)
        r.snapshot_id = snap.id
        self.evidence = snap.evidence or []
        self.finish("snapshot", "ok", "; ".join(f"{e['source']}: {e['message']}" for e in snap.errors)[:500] or None)
        self.ctx = {
            "report_type": r.type,
            "scope": scope,
            "symbol": r.symbol,
            "base": base,
            "snapshot_created_at": iso(snap.created_at),
        }
        # analysis stages
        for stage in agent.stages:
            if stage.kind == "synthesis":
                continue
            await asyncio.gather(*(self.run_skill(n) for n in stage.skills))
        # synthesis
        writer_name = agent.synthesis_skill or "report-writer"
        self.start(writer_name)
        try:
            writer = self.lib.skill(writer_name)
        except LlmConfigError:
            writer = None
        if writer is None:
            writer = Skill(name=writer_name, version="builtin", description="", evidence_groups=[],
                           inputs_from_skills=[], body=FALLBACK_WRITER_BODY)
        self._version(writer)
        req = self.request(writer, REPORT_SCHEMA, "ReportOutput")
        try:
            output = await self.call(writer_name, req, ReportOutput)
        except ProviderError as exc:
            self.finish(writer_name, "error", str(exc)[:500])
            raise
        self.finish(writer_name, "ok")
        # validation
        self.start("validation")
        validation = validate_report(output, self.evidence)
        self.finish("validation", "ok" if validation["passed"] else "error",
                    None if validation["passed"] else "部分數字或證據編號無法追溯")
        r.output = output
        r.validation = validation
        r.title = output.get("title")
        r.direction = output.get("direction")
        r.confidence = output.get("confidence")


async def run_report(report_id: int, provider: Provider, lib: LlmLibrary) -> None:
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        if report is None:
            return
        report.status = "running"
        report.started_at = utcnow()
        db.commit()
        runner = _Runner(db, report, provider, lib)
        try:
            agent = lib.agent(report.agent or AGENT_FOR_TYPE.get(report.type, ""))
            report.agent_version = agent.version
            db.commit()
            await runner.run(agent)
            report.status = "completed"
        except (LlmConfigError, ProviderError) as exc:
            report.status = "failed"
            report.error = str(exc)[:1000]
        except Exception as exc:
            log.exception("report %s failed", report_id)
            report.status = "failed"
            report.error = f"內部錯誤：{type(exc).__name__}"
        report.completed_at = utcnow()
        # Any step still pending/running ends as skipped/error.
        steps = []
        for s in report.steps or []:
            s = dict(s)
            if s["status"] in ("pending", "running"):
                s["status"] = "skipped" if s["status"] == "pending" else "error"
                s["finished_at"] = s["finished_at"] or iso(utcnow())
            steps.append(s)
        report.steps = steps
        db.commit()
    finally:
        db.close()


# --------------------------------------------------------------------------- serialization


def feedback_summary(db: Session, report_id: int, user_id: int) -> dict[str, Any]:
    counts = dict(
        db.execute(
            select(ReportFeedback.rating, func.count(ReportFeedback.id))
            .where(ReportFeedback.report_id == report_id)
            .group_by(ReportFeedback.rating)
        ).all()
    )
    mine = db.scalar(
        select(ReportFeedback.rating).where(ReportFeedback.report_id == report_id, ReportFeedback.user_id == user_id)
    )
    return {
        "useful": counts.get("useful", 0),
        "not_useful": counts.get("not_useful", 0),
        "adopted": counts.get("adopted", 0),
        "mine": mine,
    }


def report_summary(r: Report) -> dict[str, Any]:
    return {
        "id": r.id,
        "type": r.type,
        "symbol": r.symbol,
        "status": r.status,
        "title": r.title,
        "direction": r.direction,
        "confidence": r.confidence,
        "provider": r.provider,
        "model": r.model,
        "created_at": iso(r.created_at),
        "created_by": r.created_by.username if r.created_by else None,
    }


def report_out(db: Session, r: Report, user_id: int) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []
    if r.snapshot_id:
        snap = db.get(Snapshot, r.snapshot_id)
        if snap is not None:
            evidence = snap.evidence or []
    return {
        "id": r.id,
        "type": r.type,
        "symbol": r.symbol,
        "status": r.status,
        "error": r.error,
        "provider": r.provider,
        "model": r.model,
        "is_mock": r.is_mock,
        "created_by": {"id": r.created_by.id, "username": r.created_by.username} if r.created_by else None,
        "created_at": iso(r.created_at),
        "completed_at": iso(r.completed_at),
        "snapshot_id": r.snapshot_id,
        "agent": r.agent,
        "agent_version": r.agent_version,
        "skill_versions": r.skill_versions or {},
        "steps": r.steps or [],
        "output": r.output,
        "validation": r.validation,
        "evidence": evidence,
        "feedback": feedback_summary(db, r.id, user_id),
    }


