"""以 llm/**/evals 的案例跑 skill 或 agent，與 expected 比對（python -m sniffalpha.llm.eval_runner）。"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..config import get_settings
from .loader import LlmConfigError, LlmLibrary, Skill
from .prompt import FALLBACK_WRITER_BODY, build_user_prompt, evidence_for_prompt, filter_evidence
from .providers import LlmRequest, Provider, ProviderError
from .providers.registry import REAL_PROVIDERS, build_provider
from .schemas import ReportOutput, SkillOutput, strict_json_schema
from .validator import validate_report

WRITER = "report-writer"
SCHEMA_VERSION = 1
JUDGE_FIELDS = {
    "must_mention": "評審欄位，需人工或 LLM 評分",
    "must_not": "評審欄位，需人工或 LLM 評分；可字面檢查的部分見 must_not_contain / must_not_match",
}
NON_TEXT_KEYS = frozenset({"evidence_ids", "direction", "confidence", "horizon", "disclaimer", "agrees"})


@dataclass
class Check:
    name: str
    status: str
    detail: str = ""


@dataclass
class CaseResult:
    case_id: str
    status: str = "PASS"
    checks: list[Check] = field(default_factory=list)
    error: str | None = None
    headline: str = ""

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append(Check(name, "pass" if ok else "fail", "" if ok else detail))

    def skip(self, name: str, detail: str) -> None:
        self.checks.append(Check(name, "skip", detail))

    def finish(self, skipped: str | None = None) -> CaseResult:
        expected_checks = [c for c in self.checks if c.name != "validation" and c.status != "skip"]
        if skipped:
            self.status = "SKIP"
            self.headline = f"略過原因：{skipped}"
        elif self.error or any(c.status == "fail" for c in self.checks):
            self.status = "FAIL"
        elif not expected_checks:
            self.status = "SKIP"
        return self


def discover(root: Path, only: str | None = None) -> list[Path]:
    paths = sorted(root.glob("skills/*/evals/*.json")) + sorted(root.glob("agents/*/evals/*.json"))
    return [p for p in paths if only is None or p.parents[1].name == only]


def _cited(items: Iterable[dict[str, Any]]) -> set[str]:
    return {str(i) for item in items for i in item.get("evidence_ids") or []}


def _all_cited(output: Any) -> set[str]:
    if isinstance(output, dict):
        own = {str(i) for i in output.get("evidence_ids") or []}
        return own.union(*(_all_cited(v) for k, v in output.items() if k != "evidence_ids"))
    if isinstance(output, list):
        return set().union(*(_all_cited(v) for v in output))
    return set()


def skill_as_report(output: dict[str, Any]) -> dict[str, Any]:
    return {
        "summary": output.get("notes") or "",
        "key_evidence": [{"claim": f["point"], "evidence_ids": f["evidence_ids"]} for f in output["findings"]],
        "counter_arguments": [{"point": r["point"], "evidence_ids": r["evidence_ids"]} for r in output["risks"]],
        "cross_validation": [
            {"signal": m["signal"], "note": m["note"], "evidence_ids": m["evidence_ids"]} for m in output["matrix"]
        ],
    }


def _one_of(expected: dict[str, Any], key: str) -> list[Any] | None:
    if f"{key}_acceptable" in expected:
        return list(expected[f"{key}_acceptable"])
    if key in expected:
        return [expected[key]]
    return None


def _row_matches(row: dict[str, Any], spec: dict[str, Any]) -> bool:
    if spec.get("evidence_id") and spec["evidence_id"] not in (row.get("evidence_ids") or []):
        return False
    for key in ("direction", "agrees"):
        allowed = _one_of(spec, key)
        if allowed is not None and row.get(key) not in allowed:
            return False
    return True


def _check_matrix(result: CaseResult, matrix: list[dict[str, Any]], spec: dict[str, Any]) -> None:
    for key, value in spec.items():
        name = f"matrix.{key}"
        if key == "min_rows":
            result.add(name, len(matrix) >= value, f"只有 {len(matrix)} 列，至少要 {value} 列")
        elif key == "max_rows":
            result.add(name, len(matrix) <= value, f"有 {len(matrix)} 列，最多 {value} 列")
        elif key == "every_row_has_evidence_ids":
            empty = [m.get("signal", "") for m in matrix if not m.get("evidence_ids")]
            result.add(name, not value or not empty, f"沒有引用證據的列：{'、'.join(empty)}")
        elif key == "rows_must_include":
            missing = [s.get("evidence_id", json.dumps(s, ensure_ascii=False)) for s in value
                       if not any(_row_matches(m, s) for m in matrix)]
            result.add(name, not missing, f"找不到符合條件的列：{'、'.join(missing)}")
        else:
            result.skip(name, "未支援的欄位")


def _strings(node: Any) -> Iterable[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in NON_TEXT_KEYS:
                yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)


def output_text(output: dict[str, Any], kind: str) -> str:
    if kind != "skill":
        return "\n".join(_strings(output))
    parts = [f["point"] for f in output["findings"]] + [r["point"] for r in output["risks"]]
    parts += [m.get(k) or "" for m in output["matrix"] for k in ("signal", "note")]
    parts.append(output.get("notes") or "")
    return "\n".join(parts)


def _check_patterns(result: CaseResult, patterns: list[str], text: str) -> None:
    hits, bad = [], []
    for pattern in patterns:
        try:
            found = re.search(pattern, text)
        except re.error as exc:
            bad.append(f"{pattern}（{exc}）")
            continue
        if found:
            hits.append(f"{pattern} → {found.group(0)}")
    problems = ([f"符合 {'、'.join(hits)}"] if hits else []) + ([f"無效的正規式 {'、'.join(bad)}"] if bad else [])
    result.add("must_not_match", not problems, "；".join(problems))


def compare(result: CaseResult, expected: dict[str, Any], output: dict[str, Any], kind: str) -> None:
    cited = _all_cited(output)
    label_key = "stance" if kind == "skill" else "direction"
    has_matrix_spec = kind == "skill" and isinstance(expected.get("matrix"), dict)
    risks = output["risks"] if kind == "skill" else output.get("counter_arguments") or []
    for key, value in expected.items():
        if key == label_key:
            continue
        if key == "schema_version":
            if value != SCHEMA_VERSION:
                result.skip(key, f"案例為 v{value}，runner 依 v{SCHEMA_VERSION} 解讀")
        elif key == f"{label_key}_acceptable":
            got = output.get(label_key)
            result.add(label_key, got in value, f"得到 {got}，可接受 {'、'.join(map(str, value))}")
        elif key == "confidence_acceptable":
            got = output.get("confidence")
            result.add("confidence", got in value, f"得到 {got}，可接受 {'、'.join(value)}")
        elif key == "must_cite":
            missing = [i for i in value if i not in cited]
            result.add(key, not missing, f"缺少 {'、'.join(missing)}")
        elif key == "must_not_cite":
            hit = [i for i in value if i in cited]
            result.add(key, not hit, f"引用了 {'、'.join(hit)}")
        elif key == "must_not_cite_as_support" and has_matrix_spec:
            support = _cited(m for m in output["matrix"] if m.get("agrees") is True)
            hit = [i for i in value if i in support]
            result.add(key, not hit, f"agrees=true 的矩陣列引用了 {'、'.join(hit)}")
        elif key == "must_not_cite_as_support" and kind == "skill":
            result.skip(key, "沒有矩陣的 skill 交給評審判斷")
        elif key in ("must_not_contain", "must_not_match", "notes_must_contain_any") and not value:
            continue
        elif key == "must_not_contain":
            text = output_text(output, kind)
            hit = [w for w in value if w in text]
            result.add(key, not hit, f"出現 {'、'.join(hit)}")
        elif key == "must_not_match":
            _check_patterns(result, value, output_text(output, kind))
        elif key == "notes_must_start_with" and kind == "skill":
            notes = str(output.get("notes") or "").strip()
            result.add(key, notes.startswith(value), f"notes 開頭是「{notes[:20]}」")
        elif key == "notes_must_contain_any" and kind == "skill":
            notes = str(output.get("notes") or "")
            missing = ["／".join(group) for group in value if not any(w in notes for w in group)]
            result.add(key, not missing, f"notes 沒有提到 {'、'.join(missing)}")
        elif key == "risks_min_items":
            result.add(key, len(risks) >= value, f"只有 {len(risks)} 項，至少要 {value} 項")
        elif key == "matrix_must_be_empty" and kind == "skill":
            result.add(key, not value or not output["matrix"], f"matrix 有 {len(output['matrix'])} 列")
        elif key == "matrix" and has_matrix_spec:
            _check_matrix(result, output["matrix"], value)
        elif key in JUDGE_FIELDS:
            result.skip(key, JUDGE_FIELDS[key])
        else:
            result.skip(key, "未支援的欄位")


def _check_validation(result: CaseResult, validation: dict[str, Any]) -> None:
    problems = []
    if validation["untraced"]:
        problems.append(f"無法追溯的數字 {'、'.join(validation['untraced'])}")
    if validation["unknown_evidence_ids"]:
        problems.append(f"不存在的證據編號 {'、'.join(validation['unknown_evidence_ids'])}")
    result.add("validation", not problems, "；".join(problems))


class _Session:
    def __init__(self, lib: LlmLibrary, provider: Provider, case: dict[str, Any]) -> None:
        self.lib = lib
        self.provider = provider
        self.evidence: list[dict[str, Any]] = case.get("evidence") or []
        self.ctx = {k: (case.get("context") or {}).get(k)
                    for k in ("report_type", "scope", "symbol", "base", "snapshot_created_at")}
        self.outputs: dict[str, dict[str, Any]] = dict(case.get("upstream") or {})
        self.system = lib.base_prompt()

    def request(self, skill: Skill, schema_name: str) -> LlmRequest:
        evidence = filter_evidence(self.evidence, skill.evidence_groups)
        upstream: dict[str, Any] | None = None
        if skill.inputs_from_skills:
            upstream = {n: self.outputs[n] for n in skill.inputs_from_skills if n in self.outputs}
        elif schema_name == "ReportOutput":
            upstream = dict(self.outputs)
        model = ReportOutput if schema_name == "ReportOutput" else SkillOutput
        return LlmRequest(
            step=skill.name,
            system=self.system,
            user=build_user_prompt(skill.body, self.ctx, evidence, upstream, schema_name),
            schema_name=schema_name,
            schema=strict_json_schema(model),
            context={**self.ctx, "skill": skill.name, "evidence": evidence, "all_evidence": self.evidence,
                     "upstream": upstream or {}},
        )

    async def generate(self, skill: Skill, schema_name: str) -> dict[str, Any]:
        model = ReportOutput if schema_name == "ReportOutput" else SkillOutput
        res = await self.provider.generate(self.request(skill, schema_name))
        try:
            data = model.model_validate(res.data).model_dump()
        except ValidationError as exc:
            raise ProviderError(f"輸出不符合 {schema_name} schema：{exc.errors()[0].get('msg')}") from exc
        if schema_name == "SkillOutput":
            data["skill"] = skill.name
        return data


async def _run_skill_case(session: _Session, name: str, result: CaseResult) -> tuple[dict[str, Any], str] | None:
    skill = session.lib.skill(name)
    if skill is None:
        result.error = f"找不到 skill：{name}"
        return None
    schema_name = "ReportOutput" if name == WRITER else "SkillOutput"
    return await session.generate(skill, schema_name), schema_name


async def _run_agent_case(session: _Session, name: str, result: CaseResult) -> tuple[dict[str, Any], str] | None:
    try:
        agent = session.lib.agent(name)
    except LlmConfigError:
        result.error = f"找不到 agent：{name}"
        return None
    session.outputs = {}

    async def run_stage_skill(skill_name: str) -> None:
        skill = session.lib.skill(skill_name)
        if skill is None:
            result.skip(f"skill.{skill_name}", "找不到 SKILL.md，與報告流程相同略過")
            return
        try:
            session.outputs[skill_name] = await session.generate(skill, "SkillOutput")
        except ProviderError as exc:
            result.add(f"skill.{skill_name}", False, str(exc)[:200])

    for stage in agent.stages:
        if stage.kind != "synthesis":
            await asyncio.gather(*(run_stage_skill(n) for n in stage.skills))
    writer_name = agent.synthesis_skill or WRITER
    writer = session.lib.skill(writer_name) or Skill(
        name=writer_name, version="builtin", description="", evidence_groups=[], inputs_from_skills=[],
        body=FALLBACK_WRITER_BODY,
    )
    return await session.generate(writer, "ReportOutput"), "ReportOutput"


def _check_case_meta(result: CaseResult, case: dict[str, Any], skill: Skill | None,
                     evidence: list[dict]) -> str | None:
    if skill is None:
        return None
    wanted = case.get("skill_version")
    if wanted and wanted != skill.version:
        result.skip("skill_version", f"案例針對 {wanted}，目前 SKILL.md 為 {skill.version}")
    fields = (case.get("prompt_requirements") or {}).get("evidence_fields")
    if not fields:
        return None
    rows = evidence_for_prompt(filter_evidence(evidence, skill.evidence_groups))
    missing = sorted({f for f in fields for r in rows if f not in r})
    if missing:
        return f"prompt 的證據缺少欄位 {'、'.join(missing)}"
    result.add("prompt_requirements.evidence_fields", True)
    return None


def _check_agent_meta(result: CaseResult, case: dict[str, Any], lib: LlmLibrary, name: str) -> None:
    wanted = case.get("agent_version")
    if not wanted:
        return
    try:
        version = lib.agent(name).version
    except LlmConfigError:
        return
    if wanted != version:
        result.skip("agent_version", f"案例針對 {wanted}，目前 agent YAML 為 {version}")


async def run_case(lib: LlmLibrary, path: Path, provider: Provider) -> CaseResult:
    kind = "agent" if path.parents[2].name == "agents" else "skill"
    try:
        case = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return CaseResult(path.stem, error=f"無法讀取案例：{exc}").finish()
    name = str(case.get(kind) or path.parents[1].name)
    result = CaseResult(str(case.get("case_id") or f"{name}/{path.stem}"))
    expected = case.get("expected") or {}
    session = _Session(lib, provider, case)
    if kind == "skill" and (reason := _check_case_meta(result, case, lib.skill(name), session.evidence)):
        return result.finish(skipped=reason)
    if kind == "agent":
        _check_agent_meta(result, case, lib, name)
    try:
        ran = await (_run_skill_case if kind == "skill" else _run_agent_case)(session, name, result)
    except (ProviderError, LlmConfigError) as exc:
        result.error = str(exc)
        return result.finish()
    if ran is None:
        return result.finish()
    output, schema_name = ran
    report_view = skill_as_report(output) if schema_name == "SkillOutput" else output
    validation = validate_report(report_view, session.evidence)
    _check_validation(result, validation)
    result_kind = "skill" if schema_name == "SkillOutput" else "report"
    compare(result, expected, output, result_kind)
    label_key = "stance" if result_kind == "skill" else "direction"
    reference = f"（參考 {expected[label_key]}）" if label_key in expected else ""
    result.headline = f"{label_key}={output.get(label_key)}{reference} confidence={output.get('confidence')}"
    if validation["warnings"]:
        result.skip("validation.warnings", "；".join(w["message"] for w in validation["warnings"]))
    return result.finish()


def format_line(r: CaseResult) -> str:
    parts = [f"{r.status:<4}", r.case_id]
    if r.headline:
        parts.append(r.headline)
    if r.error:
        parts.append(f"錯誤：{r.error}")
    failed = [f"{c.name}：{c.detail}" for c in r.checks if c.status == "fail"]
    if failed:
        parts.append("失敗：" + "；".join(failed))
    passed = sum(c.status == "pass" for c in r.checks)
    skipped = [c.name for c in r.checks if c.status == "skip"]
    parts.append(f"通過 {passed}" + (f"、略過 {len(skipped)}（{'、'.join(skipped)}）" if skipped else ""))
    return "  ".join(parts)


def resolve_cli_provider(name: str) -> Provider:
    if name == "mock" or name not in REAL_PROVIDERS:
        return build_provider(name, api_key=None, model=None)
    from ..db import SessionLocal
    from .keys import resolve_key

    settings = get_settings()
    try:
        with SessionLocal() as db:
            api_key, _ = resolve_key(db, None, name)
    except Exception:
        api_key = settings.env_key(name)
    return build_provider(name, api_key=api_key, model=settings.model_for(name))


async def run_all(lib: LlmLibrary, paths: list[Path], provider: Provider,
                  emit: Callable[[str], None] = print, verbose: bool = False) -> list[CaseResult]:
    results = []
    for path in paths:
        r = await run_case(lib, path, provider)
        results.append(r)
        emit(format_line(r))
        if verbose:
            for c in r.checks:
                emit(f"      {c.status:<4} {c.name} {c.detail}".rstrip())
    return results


def summary(results: list[CaseResult], provider: Provider) -> str:
    counts = {s: sum(r.status == s for r in results) for s in ("PASS", "FAIL", "SKIP")}
    return (f"總計 {len(results)} 個案例：PASS {counts['PASS']}、FAIL {counts['FAIL']}、SKIP {counts['SKIP']}"
            f"（provider={provider.name}，model={provider.model}）")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sniffalpha.llm.eval_runner", description="跑 llm/**/evals 的案例")
    parser.add_argument("--provider", default="mock", help="mock（預設）、gemini、anthropic、openai")
    parser.add_argument("--only", help="只跑某個 skill 或 agent 的案例")
    parser.add_argument("--llm-dir", type=Path, help="llm 目錄，預設為 SNIFFALPHA_LLM_DIR")
    parser.add_argument("-v", "--verbose", action="store_true", help="列出每個檢查項目")
    args = parser.parse_args(argv)

    root = args.llm_dir or get_settings().llm_path
    paths = discover(root, args.only)
    if not paths:
        print(f"找不到案例：{root}" + (f"（--only {args.only}）" if args.only else ""))
        return 2
    try:
        provider = resolve_cli_provider(args.provider)
    except ProviderError as exc:
        print(f"無法建立 provider：{exc}")
        return 2
    results = asyncio.run(run_all(LlmLibrary(root), paths, provider, verbose=args.verbose))
    print(summary(results, provider))
    return 1 if any(r.status == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
