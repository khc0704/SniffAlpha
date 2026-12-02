"""Load prompts, skills and agents from SNIFFALPHA_LLM_DIR (maintained by the researcher)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

_FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)


class LlmConfigError(Exception):
    pass


@dataclass
class Skill:
    name: str
    version: str
    description: str
    evidence_groups: list[str]
    inputs_from_skills: list[str]
    body: str
    path: Path | None = None


@dataclass
class Stage:
    kind: str  # parallel | synthesis
    skills: list[str]


@dataclass
class Agent:
    name: str
    version: str
    report_type: str
    title: str
    scope: str
    stages: list[Stage]
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def synthesis_skill(self) -> str | None:
        for st in self.stages:
            if st.kind == "synthesis":
                return st.skills[0]
        return None


def parse_skill(text: str, path: Path | None = None) -> Skill:
    m = _FRONT_RE.match(text.lstrip("﻿"))
    if not m:
        raise LlmConfigError(f"{path}: missing YAML front matter")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict) or not meta.get("name"):
        raise LlmConfigError(f"{path}: front matter needs a name")
    return Skill(
        name=str(meta["name"]),
        version=str(meta.get("version", "0.0.0")),
        description=str(meta.get("description", "")),
        evidence_groups=[str(g) for g in (meta.get("evidence_groups") or [])],
        inputs_from_skills=[str(s) for s in (meta.get("inputs_from_skills") or [])],
        body=m.group(2).strip(),
        path=path,
    )


class LlmLibrary:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def base_prompt(self) -> str:
        p = self.root / "prompts" / "system" / "base.md"
        if not p.exists():
            return ""
        return p.read_text(encoding="utf-8").strip()

    def skill(self, name: str) -> Skill | None:
        p = self.root / "skills" / name / "SKILL.md"
        if not p.exists():
            return None
        return parse_skill(p.read_text(encoding="utf-8"), p)

    def agent(self, name: str) -> Agent:
        p = self.root / "agents" / f"{name}.yaml"
        if not p.exists():
            raise LlmConfigError(f"agent definition not found: {name}")
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        stages: list[Stage] = []
        for st in raw.get("stages") or []:
            if not isinstance(st, dict):
                continue
            if "parallel" in st:
                v = st["parallel"]
                stages.append(Stage("parallel", [str(x) for x in (v if isinstance(v, list) else [v])]))
            elif "synthesis" in st:
                v = st["synthesis"]
                stages.append(Stage("synthesis", [str(v[0] if isinstance(v, list) else v)]))
            elif "sequential" in st:
                v = st["sequential"]
                for x in v if isinstance(v, list) else [v]:
                    stages.append(Stage("parallel", [str(x)]))
        if not stages:
            raise LlmConfigError(f"agent {name} has no stages")
        return Agent(
            name=str(raw.get("name", name)),
            version=str(raw.get("version", "0.0.0")),
            report_type=str(raw.get("report_type", "")),
            title=str(raw.get("title", name)),
            scope=str(raw.get("scope", "coin")),
            stages=stages,
            raw=raw,
        )
