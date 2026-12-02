"""Prompt assembly (CONTRACTS section 6.3)."""

from __future__ import annotations

import json
from typing import Any

EVIDENCE_FIELDS = ("id", "label", "value", "unit", "source", "as_of", "meta")
PROMPT_META_EXCLUDE = {"news": frozenset({"url"})}

FALLBACK_WRITER_BODY = (
    "# report-writer（後端內建備用指示）\n\n"
    "根據 `## Upstream Skill Outputs` 與 `## Evidence` 撰寫最終研究報告，輸出 ReportOutput JSON。"
    "所有數字必須照抄證據值，每個論點都要引用存在的證據編號，使用繁體中文。"
)


def filter_evidence(evidence: list[dict[str, Any]], groups: list[str]) -> list[dict[str, Any]]:
    if not groups:
        return list(evidence)
    wanted = set(groups)
    return [e for e in evidence if e.get("group") in wanted]


def _prompt_meta(e: dict[str, Any]) -> dict[str, Any]:
    drop = PROMPT_META_EXCLUDE.get(e.get("group") or "", frozenset())
    return {k: v for k, v in (e.get("meta") or {}).items() if k not in drop}


def evidence_for_prompt(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**{k: e.get(k) for k in EVIDENCE_FIELDS}, "meta": _prompt_meta(e)} for e in evidence]


def build_user_prompt(
    skill_body: str,
    context: dict[str, Any],
    evidence: list[dict[str, Any]],
    upstream: dict[str, Any] | None,
    schema_name: str,
) -> str:
    parts = [skill_body.strip()]
    ctx_lines = [f"- report_type: {context.get('report_type')}", f"- scope: {context.get('scope')}"]
    if context.get("symbol"):
        ctx_lines.append(f"- symbol: {context['symbol']}（base: {context.get('base')}）")
    ctx_lines.append(f"- snapshot_created_at: {context.get('snapshot_created_at')}")
    parts.append("## Task Context\n" + "\n".join(ctx_lines))
    parts.append(
        "## Evidence\n```json\n"
        + json.dumps(evidence_for_prompt(evidence), ensure_ascii=False, indent=1)
        + "\n```"
    )
    if upstream is not None:
        parts.append(
            "## Upstream Skill Outputs\n```json\n" + json.dumps(upstream, ensure_ascii=False, indent=1) + "\n```"
        )
    parts.append(f"## Output\n只輸出一個符合 {schema_name} JSON Schema 的 JSON 物件，不要有其他文字。")
    return "\n\n".join(parts)
