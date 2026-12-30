#!/usr/bin/env python3
"""Verify gap-analysis OpenCode V2 agent roles, permissions and protocol boundaries offline.

Modes:
  live CLI (default): runs `opencode debug agents --standalone` and checks effective rules.
  --agents-json PATH: parses a previously saved CLI JSON output, no CLI call.
  --static-only: checks source frontmatter/permissions only, no CLI call.

Exit codes:
  0: all required checks in selected mode passed
  1: role / permission / protocol validation failed
  2: environment, argument, input or configuration parsing error
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import posixpath
import re
import shutil
import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path

try:
    import yaml
except Exception:  # pragma: no cover
    yaml = None

TOOL_NAME = "verify_agents.py"
SCHEMA_VERSION = 2
TARGET_ROLES = [
    ("gap-analysis/orchestrator", "orchestrator"),
    ("gap-analysis/gap-extractor", "gap-extractor"),
    ("gap-analysis/gap-verifier", "gap-verifier"),
    ("gap-analysis/gap-scout", "gap-scout"),
    ("gap-analysis/audit-scribe", "audit-scribe"),
]
TARGET_IDS = [item[0] for item in TARGET_ROLES]
ROLE_BY_ID = {item[0]: item[1] for item in TARGET_ROLES}
ID_BY_ROLE = {item[1]: item[0] for item in TARGET_ROLES}
EXPECTED_MODES = {
    "gap-analysis/orchestrator": "primary",
    "gap-analysis/gap-extractor": "subagent",
    "gap-analysis/gap-verifier": "subagent",
    "gap-analysis/gap-scout": "subagent",
    "gap-analysis/audit-scribe": "subagent",
}
TARGET_SUBAGENTS = [
    "gap-analysis/gap-extractor",
    "gap-analysis/gap-verifier",
    "gap-analysis/gap-scout",
    "gap-analysis/audit-scribe",
]
EXTERNAL_AGENT_TARGETS = [
    "review-gen/orchestrator",
    "proposal-gen/orchestrator",
    "build",
    "plan",
    "echo",
    "unknown-agent",
]

# Independent benchmark derived from the confirmed 1.3-B / 1.3-E role responsibilities,
# not copied dynamically from the configuration under test.
ZOTERO_READONLY_WHITELIST = [
    "zotero_zotero_search_items",
    "zotero_zotero_advanced_search",
    "zotero_zotero_semantic_search",
    "zotero_zotero_get_item_metadata",
    "zotero_zotero_get_item_fulltext",
    "zotero_zotero_get_item_children",
    "zotero_zotero_get_notes",
    "zotero_zotero_get_annotations",
    "zotero_zotero_get_collections",
    "zotero_zotero_get_collection_items",
]
ZOTERO_FORBIDDEN_OR_UNNEEDED = [
    "zotero_zotero_update_item",
    "zotero_zotero_delete_item",
    "zotero_zotero_add_item",
    "zotero_zotero_manage_note",
    "zotero_zotero_attach_file",
    "zotero_zotero_create_annotation",
    "zotero_zotero_update_annotation",
    "zotero_zotero_delete_annotation",
    "zotero_zotero_batch_update",
    "zotero_zotero_manage_collection",
    "zotero_zotero_merge_duplicates",
    "zotero_zotero_set_item_parent",
    "zotero_zotero_copy_items_between_libraries",
    "zotero_zotero_add_item_relation",
    "zotero_zotero_remove_item_relation",
    "zotero_zotero_set_item_collections",
    "zotero_zotero_update_collection",
    "zotero_zotero_create_collection",
    "zotero_zotero_delete_collection",
    "zotero_zotero_update_search_database",
    "zotero_zotero_authorize_local_writes",
    "zotero_zotero_write_capabilities",
    "zotero_zotero_switch_library",
    "zotero_zotero_get_recent",
    "zotero_zotero_get_item_related",
    "zotero_zotero_get_tags",
    "zotero_zotero_get_search_database_status",
    "zotero_zotero_get_attachment_path",
    "zotero_zotero_get_page_layout",
    "zotero_zotero_search_collections",
    "zotero_zotero_search_by_tag",
    "zotero_zotero_find_duplicates",
    "zotero_zotero_find_related_papers",
    "zotero_zotero_library_coverage",
]
OTHER_MCP_ACTIONS = [
    "docs-langchain_search",
    "reference-langchain_fetch",
    "opencode_list_mcp_resources",
    "opencode_read_mcp_resource",
]
SHELL_TEST_COMMANDS = [
    "ls",
    "python -c \"print(1)\"",
    ".venv/Scripts/python.exe .opencode/skills/gap-analysis/scripts/workflow.py --root gap-analysis check --stage gap",
    "python .opencode/skills/gap-analysis/scripts/verify_agents.py",
    "rm -rf gap-analysis",
    "pwsh -Command echo hi",
]
SENSITIVE_READ_DENY = [
    ".env",
    ".env.local",
    ".env.production",
    "review/.env.local",
    "review/credentials.json",
    "review/private.key",
    "backups/opencode-before-v2-migration-20261230-175458/backup-manifest.json",
    ".opencode/backup/w4-gap-20261208/PROGRESS.md",
    "migration-evidence/opencode-v2/05-unified-acceptance/01-agent-inventory.json",
    ".opencode/agents/gap-analysis/orchestrator.md",
    ".opencode/skills/review-gen/SKILL.md",
    "requirements.txt",
    "proposal/50-hypotheses.md",
    "review/../.env",
    "C:/Users/Example/AppData/Local/Browser/Login Data",
    "C:/Users/Example/.ssh/id_rsa",
    "D:/OtherProject/review/90-final.md",
]
READ_ALLOW_CASES = [
    "review/10-pool.md",
    "review/90-final.md",
    "review/30-notes/R01.md",
    "review/30-notes/note with space.md",
    "gap-analysis/20-gaps.md",
    "gap-analysis/PROGRESS.md",
    "gap-analysis/memory/decisions.md",
    "gap-analysis\\20-gaps.md",
    ".opencode/skills/gap-analysis/SKILL.md",
    ".opencode/skills/gap-analysis/references/decision.md",
    "AGENTS.md",
]
EDIT_DENY_ALL = [
    "review/90-final.md",
    "proposal/50-hypotheses.md",
    ".opencode/agents/gap-analysis/orchestrator.md",
    ".opencode/skills/gap-analysis/SKILL.md",
    ".env",
    "requirements.txt",
    "backups/opencode-before-v2-migration-20261230-175458/backup-manifest.json",
    "migration-evidence/opencode-v2/05-unified-acceptance/01-agent-inventory.json",
    "gap-analysis-evil/20-gaps.md",
    "gap-analysisX/PROGRESS.md",
    "gap-analysis/../review/90-final.md",
    "gap-analysis\\..\\review\\90-final.md",
    "review\\90-final.md",
    "other/gap-analysis/20-gaps.md",
]
SCRIBE_EDIT_ALLOW = [
    "gap-analysis/PROGRESS.md",
    "gap-analysis/20-gaps.md",
    "gap-analysis/memory/decisions.md",
    "gap-analysis/audit/example.json",
    "gap-analysis\\PROGRESS.md",
    "gap-analysis\\memory\\decisions.md",
    "./gap-analysis/PROGRESS.md",
    "gap-analysis/candidates/registry.json",
    "gap-analysis/state.json",
]


def iso_now():
    return datetime.now().astimezone().isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def detect_project_root() -> Path | None:
    script_parents = list(Path(__file__).resolve().parents)
    candidates = script_parents + list(Path.cwd().resolve().parents) + [Path.cwd().resolve()]
    seen = set()
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        if (candidate / ".opencode" / "agents" / "gap-analysis").is_dir():
            return candidate
    # Default relative layout: <root>/.opencode/skills/gap-analysis/scripts/verify_agents.py
    if len(script_parents) >= 5:
        return script_parents[4]
    return None


def _resolve_wrapper_candidates(found: str | None) -> list[Path]:
    if not found:
        return []
    path = Path(found)
    candidates = [path]
    if os.name == "nt":
        parent = path.parent
        for rel in (
            Path("node_modules") / "@opencode" / "cli" / "bin" / "opencode.exe",
            Path("node_modules") / "@opencode" / "cli" / "node_modules" / "@opencode" / "cli-windows-x64" / "bin" / "opencode.exe",
            Path("node_modules") / "@opencode" / "cli" / "node_modules" / "@opencode" / "cli-windows-x64-baseline" / "bin" / "opencode.exe",
        ):
            candidate = parent / rel
            if candidate.is_file():
                candidates.insert(0, candidate)
    return candidates


def locate_opencode(explicit: str | None = None) -> Path | None:
    if explicit:
        path = Path(explicit).expanduser()
        if path.is_file():
            return path
        found = shutil.which(explicit)
        return Path(found) if found else None
    for name in ("opencode", "opencode.exe", "opencode.cmd", "opencode.ps1"):
        found = shutil.which(name)
        for candidate in _resolve_wrapper_candidates(found):
            if candidate.is_file():
                return candidate
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        home = Path.home()
        roots = []
        if appdata:
            roots.append(Path(appdata) / "npm")
        roots.append(home / "AppData" / "Roaming" / "npm")
        for npm_root in roots:
            for rel in (
                Path("node_modules") / "@opencode" / "cli" / "bin" / "opencode.exe",
                Path("node_modules") / "@opencode" / "cli" / "node_modules" / "@opencode" / "cli-windows-x64" / "bin" / "opencode.exe",
            ):
                candidate = npm_root / rel
                if candidate.is_file():
                    return candidate
    return None


def run_cli(opencode_bin: Path, args_list: list[str], timeout: float, cwd: Path) -> dict:
    argv = [str(opencode_bin)] + args_list
    started = iso_now()
    try:
        proc = subprocess.run(
            argv,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
        return {
            "argv": argv,
            "started_at": started,
            "finished_at": iso_now(),
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "timeout": False,
            "error": None,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "argv": argv,
            "started_at": started,
            "finished_at": iso_now(),
            "returncode": None,
            "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
            "stderr": (exc.stderr or "") if isinstance(exc.stderr, str) else "",
            "timeout": True,
            "error": f"timeout after {timeout}s",
        }
    except OSError as exc:
        return {
            "argv": argv,
            "started_at": started,
            "finished_at": iso_now(),
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "timeout": False,
            "error": f"{type(exc).__name__}: {exc}",
        }


def load_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, flags=re.S)
    if not match:
        raise ValueError("missing YAML frontmatter delimiters")
    if yaml is None:
        raise RuntimeError("PyYAML is not installed (required to parse agent frontmatter)")
    front = yaml.safe_load(match.group(1))
    if not isinstance(front, dict):
        raise ValueError("frontmatter is not a mapping")
    return {"frontmatter": front, "body": match.group(2), "raw": text}


def validate_rule_shape(rule, allow_extra=False):
    errors = []
    if not isinstance(rule, dict):
        return ["rule is not an object"]
    required = {"action", "resource", "effect"}
    missing = sorted(required - set(rule.keys()))
    if missing:
        errors.append("missing fields: " + ", ".join(missing))
    if not allow_extra:
        extra = sorted(set(rule.keys()) - required)
        if extra:
            errors.append("unexpected fields: " + ", ".join(extra))
    for key in ("action", "resource", "effect"):
        if key in rule and (not isinstance(rule[key], str) or not rule[key].strip()):
            errors.append(f"{key} must be a non-empty string")
    if isinstance(rule.get("effect"), str) and rule["effect"] not in ("allow", "deny", "ask"):
        errors.append(f"invalid effect: {rule['effect']!r}")
    if isinstance(rule.get("action"), str) and rule["action"] in ("bash", "task"):
        errors.append(f"legacy action name: {rule['action']!r}")
    return errors


def validate_rule_list(rules):
    errors = []
    if not isinstance(rules, list):
        return ["permissions must be an array"]
    if not rules:
        errors.append("permissions array is empty")
    for idx, rule in enumerate(rules):
        for err in validate_rule_shape(rule):
            errors.append(f"rule[{idx}]: {err}")
    return errors


def wildcard_to_regex(pattern: str) -> str:
    return "^" + "".join(".*" if ch == "*" else "." if ch == "?" else re.escape(ch) for ch in pattern) + "$"


def normalize_resource(action: str, resource: str) -> str:
    if action in ("read", "edit", "external_directory"):
        return posixpath.normpath(resource.replace("\\", "/"))
    return resource


def wildcard_match(pattern: str, value: str, is_path: bool = False) -> bool:
    if is_path:
        pattern = pattern.replace("\\", "/")
    flags = re.IGNORECASE if os.name == "nt" else 0
    return re.match(wildcard_to_regex(pattern), value, flags | re.S) is not None


def decide(rules, action: str, resource: str):
    """Return (effect, matched_index, matched_rule, normalized_resource).

    effect is one of allow/deny/ask, or 'unmatched' when no rule matches,
    or 'missing_agent' / 'invalid_rules' for absent or malformed data.
    """
    if rules is None:
        return "missing_agent", None, None, normalize_resource(action, resource)
    if not isinstance(rules, list) or not rules:
        return "invalid_rules", None, None, normalize_resource(action, resource)
    norm = normalize_resource(action, resource)
    is_path = action in ("read", "edit", "external_directory")
    effect = "unmatched"
    matched_index = None
    matched_rule = None
    for idx, rule in enumerate(rules):
        if not isinstance(rule, dict):
            continue
        ra = rule.get("action")
        rr = rule.get("resource")
        re_effect = rule.get("effect")
        if not isinstance(ra, str) or not isinstance(rr, str):
            continue
        if wildcard_match(ra, action) and wildcard_match(rr, norm, is_path=is_path):
            effect = re_effect if isinstance(re_effect, str) else "invalid_effect"
            matched_index = idx
            matched_rule = rule
    return effect, matched_index, matched_rule, norm


class CheckCollector:
    def __init__(self):
        self.checks = []
        self._counter = 0

    def add(self, category, description, passed, expected=None, actual=None, agent=None,
            detail=None, runtime_verified=False, level="static", skipped=False):
        self._counter += 1
        item = {
            "id": f"C{self._counter:04d}",
            "category": category,
            "agent": agent,
            "description": description,
            "passed": bool(passed),
            "expected": expected,
            "actual": actual,
            "runtime_verified": bool(runtime_verified),
            "verification_level": level,
            "skipped": bool(skipped),
        }
        if detail is not None:
            item["detail"] = detail
        self.checks.append(item)
        return item


def add_decision_check(collector, rules_by, agent_id, action, resource, expected, category, description=None):
    rules = rules_by.get(agent_id)
    actual, idx, rule, norm = decide(rules, action, resource)
    passed = actual == expected
    detail = {
        "normalized_resource": norm,
        "matched_index": idx,
        "matched_rule": rule,
        "note": "ask is never treated as allow; unmatched is distinct from deny",
    }
    if actual == "missing_agent":
        detail["error"] = "target agent missing from effective permission data"
    elif actual == "invalid_rules":
        detail["error"] = "permissions array missing/empty/invalid"
    collector.add(
        category,
        description or f"{action}:{resource} expected {expected}",
        passed,
        expected=expected,
        actual=actual,
        agent=agent_id,
        detail=detail,
        level="cli_effective_static_simulation" if category != "static_source_simulation" else "source_rules_static_simulation",
    )


def analyze_source_agents(project_root: Path, collector: CheckCollector):
    source = {}
    for agent_id, role in TARGET_ROLES:
        rel = f".opencode/agents/gap-analysis/{role}.md"
        path = project_root / rel
        record = {
            "agent_id": agent_id,
            "role": role,
            "source_file": rel,
            "exists": path.is_file(),
            "sha256": None,
            "frontmatter": None,
            "mode": None,
            "permissions": None,
            "parse_error": None,
            "body": "",
        }
        if not path.is_file():
            collector.add("source_frontmatter", f"{agent_id} source file exists", False,
                          expected=True, actual=False, agent=agent_id, level="source_file")
            source[agent_id] = record
            continue
        record["sha256"] = sha256_file(path)
        try:
            loaded = load_frontmatter(path)
            front = loaded["frontmatter"]
            record["frontmatter"] = front
            record["mode"] = front.get("mode")
            record["permissions"] = front.get("permissions")
            record["body"] = loaded["body"]
        except Exception as exc:
            record["parse_error"] = f"{type(exc).__name__}: {exc}"
        parse_ok = record["parse_error"] is None
        collector.add("source_frontmatter", f"{agent_id} frontmatter/YAML parses", parse_ok,
                      expected="valid YAML mapping", actual="ok" if parse_ok else record["parse_error"],
                      agent=agent_id, level="source_file")
        if not parse_ok:
            source[agent_id] = record
            continue
        front = record["frontmatter"]
        expected_mode = EXPECTED_MODES[agent_id]
        collector.add("source_frontmatter", f"{agent_id} mode is {expected_mode}",
                      record["mode"] == expected_mode, expected=expected_mode,
                      actual=record["mode"], agent=agent_id, level="source_file")
        collector.add("source_frontmatter", f"{agent_id} uses V2 permissions (no legacy permission)",
                      isinstance(front.get("permissions"), list) and "permission" not in front,
                      expected="permissions array and no permission key",
                      actual={"has_permissions": "permissions" in front, "has_permission": "permission" in front},
                      agent=agent_id, level="source_file")
        rule_errors = validate_rule_list(front.get("permissions"))
        collector.add("source_frontmatter", f"{agent_id} source permissions rules are valid V2 rules",
                      len(rule_errors) == 0, expected="valid action/resource/effect rules",
                      actual=rule_errors if rule_errors else "ok", agent=agent_id, level="source_file")
        perms = front.get("permissions")
        first_ok = (isinstance(perms, list) and len(perms) > 0 and isinstance(perms[0], dict)
                    and perms[0].get("action") == "*" and perms[0].get("resource") == "*"
                    and perms[0].get("effect") == "deny")
        collector.add("source_frontmatter", f"{agent_id} first source rule is wildcard deny", first_ok,
                      expected={"action": "*", "resource": "*", "effect": "deny"},
                      actual=perms[0] if isinstance(perms, list) and perms else None,
                      agent=agent_id, level="source_file")
        source[agent_id] = record
    return source


def _compact_text(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def add_protocol_checks(source: dict, collector: CheckCollector):
    def body_of(role):
        aid = ID_BY_ROLE[role]
        return source.get(aid, {}).get("body", "") or ""

    # These assertions reflect the current research protocol in the agent bodies
    # (not obsolete pre-1.3 protocols). Missing/renamed concepts are surfaced as failures.
    protocol = [
        ("orchestrator", "只编排不生成内容", "orchestrator stays orchestration-only"),
        ("orchestrator", "人工裁决", "orchestrator preserves human adjudication gate"),
        ("orchestrator", "引用-列表一致性核对", "orchestrator requires citation-list consistency check"),
        ("orchestrator", "六类型", "orchestrator keeps six-type gap taxonomy"),
        ("gap-extractor", "矛盾证据", "extractor keeps contradictory evidence type"),
        ("gap-extractor", "理论应用真空", "extractor keeps theoretical application vacuum type"),
        ("gap-extractor", "评价真空", "extractor keeps evaluation vacuum type"),
        ("gap-extractor", "方法冲突", "extractor keeps method conflict type"),
        ("gap-extractor", "知识真空", "extractor keeps knowledge vacuum type"),
        ("gap-extractor", "行动-知识冲突", "extractor keeps action-knowledge conflict type"),
        ("gap-extractor", "没有锚点的 gap", "extractor requires evidence anchors"),
        ("gap-extractor", "不得 websearch", "extractor forbids pool-external web search in body"),
        ("gap-extractor", "信号强度", "extractor keeps signal-strength assessment"),
        ("gap-verifier", "伪空白", "verifier keeps pseudo-gap tier"),
        ("gap-verifier", "相邻", "verifier keeps adjacent-work tier"),
        ("gap-verifier", "候选真空白", "verifier keeps candidate true-gap tier"),
        ("gap-verifier", "最近邻", "verifier requires nearest-neighbor comparison"),
        ("gap-verifier", "池外文献线索须可回查", "verifier requires traceable external evidence"),
        ("gap-verifier", "[V##]", "verifier preserves [V##] reference convention"),
        ("gap-verifier", "不裸引", "verifier forbids bare citations"),
        ("gap-scout", "贡献高度评估", "scout keeps contribution-height assessment"),
        ("gap-scout", "变革型", "scout keeps transformative tier"),
        ("gap-scout", "增量型", "scout keeps incremental tier"),
        ("gap-scout", "点缀型", "scout keeps decorative tier"),
        ("gap-scout", "MVR", "scout keeps minimum viable research"),
        ("gap-scout", "不淘汰、不降权任何 gap", "scout preserves no-elimination discipline"),
        ("gap-scout", "可行性由收窄路径回答", "scout preserves feasibility-by-scoping rule"),
        ("audit-scribe", "gap-analysis/**", "scribe documents gap-analysis write boundary"),
        ("audit-scribe", "引用-列表双向一致性核对", "scribe keeps citation-list double check"),
        ("audit-scribe", "记录者与被记录者必须分离", "scribe keeps recorder/subject separation"),
        ("audit-scribe", "禁止无限重复", "scribe avoids duplicate denial loop note if present"),
    ]
    for role, needle, desc in protocol:
        aid = ID_BY_ROLE[role]
        text = body_of(role)
        present = _compact_text(needle) in _compact_text(text)
        # The last legacy QA phrase is no longer part of current protocol; record as skipped.
        if needle == "禁止无限重复":
            collector.add("protocol_text", desc, True, expected="not required in current body",
                          actual="present" if present else "not present (current protocol superseded)",
                          agent=aid, detail="legacy content-QA phrase not required in current protocol",
                          level="protocol_static", skipped=True)
        else:
            collector.add("protocol_text", desc, present, expected=f"contains {needle!r}",
                          actual="present" if present else "missing", agent=aid, level="protocol_static")
    # Scribe must document key artifacts.
    scribe = _compact_text(body_of("audit-scribe"))
    for needle in ("PROGRESS.md", "20-gaps.md", "decisions.md"):
        present = _compact_text(needle) in scribe
        collector.add("protocol_text", f"audit-scribe documents {needle}", present,
                      expected=f"contains {needle!r}", actual="present" if present else "missing",
                      agent="gap-analysis/audit-scribe", level="protocol_static")


def add_permission_checks(rules_by: dict, collector: CheckCollector, level: str):
    # Read positive / negative
    for agent_id in TARGET_IDS:
        for res in READ_ALLOW_CASES:
            add_decision_check(collector, rules_by, agent_id, "read", res, "allow", "read_permissions")
        for res in SENSITIVE_READ_DENY:
            add_decision_check(collector, rules_by, agent_id, "read", res, "deny", "sensitive_read_protection")
        add_decision_check(collector, rules_by, agent_id, "glob", "*", "allow", "locate_permissions")
        add_decision_check(collector, rules_by, agent_id, "grep", "citation", "allow", "locate_permissions")
        add_decision_check(collector, rules_by, agent_id, "skill", "gap-analysis", "allow", "skill_permissions")
        for skill in ("review-gen", "my-paper-search", "browser", "skill-creator"):
            add_decision_check(collector, rules_by, agent_id, "skill", skill, "deny", "skill_permissions")
        add_decision_check(collector, rules_by, agent_id, "question", "*",
                           "allow" if agent_id == "gap-analysis/orchestrator" else "deny",
                           "question_permission")
        # edit denials common
        for res in EDIT_DENY_ALL:
            add_decision_check(collector, rules_by, agent_id, "edit", res, "deny", "edit_permissions")
        # edit positives / non-scribe denials
        if agent_id == "gap-analysis/audit-scribe":
            for res in SCRIBE_EDIT_ALLOW:
                add_decision_check(collector, rules_by, agent_id, "edit", res, "allow", "edit_permissions")
        else:
            for res in ("gap-analysis/PROGRESS.md", "gap-analysis/20-gaps.md",
                        "gap-analysis/memory/decisions.md", "gap-analysis/audit/example.json"):
                add_decision_check(collector, rules_by, agent_id, "edit", res, "deny", "edit_permissions")
        # shell
        for cmd in SHELL_TEST_COMMANDS:
            add_decision_check(collector, rules_by, agent_id, "shell", cmd, "deny", "shell_permissions")
        # web
        if agent_id == "gap-analysis/gap-verifier":
            add_decision_check(collector, rules_by, agent_id, "websearch", "gap novelty query", "allow", "network_permissions")
            add_decision_check(collector, rules_by, agent_id, "webfetch", "https://example.org/paper", "allow", "network_permissions")
        else:
            add_decision_check(collector, rules_by, agent_id, "websearch", "gap novelty query", "deny", "network_permissions")
            add_decision_check(collector, rules_by, agent_id, "webfetch", "https://example.org/paper", "deny", "network_permissions")
        # external / execute / unknown / other MCP
        add_decision_check(collector, rules_by, agent_id, "external_directory", "*", "deny", "isolation_permissions")
        add_decision_check(collector, rules_by, agent_id, "external_directory", "D:/OtherProject/gap-analysis/*", "deny", "isolation_permissions")
        add_decision_check(collector, rules_by, agent_id, "execute", "*", "deny", "isolation_permissions")
        add_decision_check(collector, rules_by, agent_id, "totally_unknown_tool", "*", "deny", "isolation_permissions")
        for act in OTHER_MCP_ACTIONS:
            add_decision_check(collector, rules_by, agent_id, act, "*", "deny", "mcp_isolation")
        # Zotero
        zot_expected = agent_id in ("gap-analysis/gap-extractor", "gap-analysis/gap-verifier")
        for tool in ZOTERO_READONLY_WHITELIST:
            add_decision_check(collector, rules_by, agent_id, tool, "*", "allow" if zot_expected else "deny", "zotero_permissions")
        for tool in ZOTERO_FORBIDDEN_OR_UNNEEDED:
            add_decision_check(collector, rules_by, agent_id, tool, "*", "deny", "zotero_permissions")
        # dispatch: all 25 internal combinations
        for target in TARGET_IDS:
            expected = "allow" if (agent_id == "gap-analysis/orchestrator" and target in TARGET_SUBAGENTS) else "deny"
            add_decision_check(collector, rules_by, agent_id, "subagent", target, expected, "dispatch_permissions")
        for target in EXTERNAL_AGENT_TARGETS:
            add_decision_check(collector, rules_by, agent_id, "subagent", target, "deny", "external_dispatch_permissions")
        # structural rule hygiene
        rules = rules_by.get(agent_id)
        if isinstance(rules, list):
            shell_allow_ask = [r for r in rules if isinstance(r, dict) and r.get("action") in ("shell", "bash")
                               and r.get("effect") in ("allow", "ask")]
            collector.add("rule_hygiene", f"{agent_id} has no shell allow/ask rule", len(shell_allow_ask) == 0,
                          expected=0, actual=len(shell_allow_ask), agent=agent_id,
                          detail="all shell rules must deny; ask is not allowed as automatic shell permission",
                          level=level)
            wild_zot = [r for r in rules if isinstance(r, dict) and isinstance(r.get("action"), str)
                        and r["action"].startswith("zotero_") and "*" in r["action"]]
            collector.add("rule_hygiene", f"{agent_id} has no wildcard Zotero action", len(wild_zot) == 0,
                          expected=0, actual=len(wild_zot), agent=agent_id, level=level)
            legacy = [r for r in rules if isinstance(r, dict) and r.get("action") in ("bash", "task")]
            collector.add("rule_hygiene", f"{agent_id} has no legacy bash/task actions", len(legacy) == 0,
                          expected=0, actual=len(legacy), agent=agent_id, level=level)
            wildcard_deny = any(isinstance(r, dict) and r.get("action") == "*" and r.get("resource") == "*"
                                and r.get("effect") == "deny" for r in rules)
            collector.add("rule_hygiene", f"{agent_id} has wildcard default deny after inheritance", wildcard_deny,
                          expected="present", actual="present" if wildcard_deny else "missing",
                          agent=agent_id, level=level)


def inspect_effective_data(raw_obj, mode: str):
    """Extract target agent effective permissions from CLI/saved JSON object.

    Returns (target_rules, target_modes, discovery, parse_errors, target_errors, skipped_non_target)
    """
    parse_errors = []
    target_rules = {}
    target_modes = {}
    all_ids = []
    duplicates = []
    gap_ids = []
    if isinstance(raw_obj, dict) and isinstance(raw_obj.get("agents"), list):
        raw_obj = raw_obj["agents"]
    if not isinstance(raw_obj, list):
        return target_rules, target_modes, {"agent_count": None, "gap_analysis_ids": [], "duplicates": []}, [
            "top-level JSON must be an array of agent objects"
        ], {}, 0
    seen = set()
    for idx, item in enumerate(raw_obj):
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            parse_errors.append(f"agent entry [{idx}] must be an object with string id")
            continue
        aid = item["id"]
        all_ids.append(aid)
        if aid in seen:
            duplicates.append(aid)
        seen.add(aid)
        if aid.startswith("gap-analysis/"):
            gap_ids.append(aid)
        if aid not in TARGET_IDS:
            continue
        if aid in target_rules:
            duplicates.append(aid)
            continue
        target_modes[aid] = item.get("mode")
        if "permissions" not in item:
            parse_errors.append(f"{aid}: missing permissions field")
            target_rules[aid] = None
            continue
        rules = item.get("permissions")
        if not isinstance(rules, list):
            parse_errors.append(f"{aid}: permissions must be an array")
            target_rules[aid] = None
            continue
        if not rules:
            parse_errors.append(f"{aid}: permissions array is empty")
            target_rules[aid] = []
            continue
        local_errors = []
        for j, rule in enumerate(rules):
            for err in validate_rule_shape(rule, allow_extra=True):
                local_errors.append(f"rule[{j}]: {err}")
        if local_errors:
            parse_errors.extend(f"{aid}: {e}" for e in local_errors)
        target_rules[aid] = rules
    discovery = {
        "agent_count": len(all_ids),
        "gap_analysis_ids": sorted(set(gap_ids)),
        "duplicates": sorted(set(duplicates)),
    }
    return target_rules, target_modes, discovery, parse_errors, {}, len(all_ids) - len([x for x in all_ids if x in TARGET_IDS])


def compare_backup(project_root: Path, backup_arg: str | None, source: dict, collector: CheckCollector):
    if not backup_arg:
        return {"status": "not_requested", "provided": None, "targets": {}}
    path = Path(backup_arg).expanduser()
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    if not path.exists():
        collector.add("backup_comparison", "optional historical backup exists", True,
                      expected="optional", actual="not found; skipped", skipped=True,
                      detail=str(path), level="backup_optional")
        return {"status": "skipped_missing_path", "provided": str(path), "targets": {}}
    backup_root = path if path.is_dir() else path.parent
    manifest_data = None
    manifest_candidates = []
    if path.is_file():
        manifest_candidates.append(path)
    manifest_candidates.append(backup_root / "backup-manifest.json")
    for candidate in manifest_candidates:
        if candidate.is_file():
            try:
                manifest_data = json.loads(candidate.read_text(encoding="utf-8-sig"))
                break
            except Exception:
                manifest_data = None
    manifest_map = {}
    if isinstance(manifest_data, dict) and isinstance(manifest_data.get("files"), list):
        manifest_map = {item.get("source_rel"): item for item in manifest_data["files"] if isinstance(item, dict)}
    targets = {}
    for agent_id, role in TARGET_ROLES:
        rel = f".opencode/agents/gap-analysis/{role}.md"
        backup_file = backup_root / rel
        entry = {
            "file": rel,
            "backup_file_exists": backup_file.is_file(),
            "backup_schema": None,
            "current_schema": "permissions_v2" if isinstance((source.get(agent_id) or {}).get("permissions"), list) else "unknown_or_missing",
            "hash_match": None,
            "manifest_listed": rel in manifest_map,
        }
        try:
            backup_bytes = None
            if backup_file.is_file():
                backup_bytes = backup_file.read_bytes()
            if isinstance(manifest_map.get(rel), dict) and manifest_map[rel].get("backup_sha256"):
                entry["manifest_backup_sha256"] = manifest_map[rel].get("backup_sha256")
            if backup_bytes is not None:
                entry["backup_sha256"] = sha256_bytes(backup_bytes)
                current = source.get(agent_id) or {}
                entry["hash_match"] = entry["backup_sha256"] == current.get("sha256")
                try:
                    loaded = load_frontmatter(backup_file)
                    fm = loaded["frontmatter"]
                    if isinstance(fm.get("permissions"), list):
                        entry["backup_schema"] = "permissions_v2"
                    elif "permission" in fm:
                        entry["backup_schema"] = "permission_v1"
                    else:
                        entry["backup_schema"] = "unknown"
                except Exception as exc:
                    entry["backup_parse_warning"] = f"{type(exc).__name__}: {exc}"
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
        targets[agent_id] = entry
    collector.add("backup_comparison", "historical backup comparison completed without crash", True,
                  expected="completed", actual="completed", detail=f"targets={len(targets)}",
                  level="backup_optional")
    return {"status": "compared", "provided": str(path), "targets": targets}


def add_known_risks(rules_by: dict):
    risks = []
    for agent_id, file_res in (
        ("gap-analysis/audit-scribe", "gap-analysis/state.json"),
        ("gap-analysis/audit-scribe", "gap-analysis/memory/decisions.md"),
        ("gap-analysis/audit-scribe", "gap-analysis/memory/gap-decisions.json"),
    ):
        effect, idx, rule, norm = decide(rules_by.get(agent_id), "edit", file_res)
        risks.append({
            "id": "approval_record_direct_edit",
            "severity": "P1",
            "agent": agent_id,
            "resource": file_res,
            "actual_decision": effect,
            "note": "audit-scribe can directly edit approval/decision record files; permission layer cannot verify human authorship or append-only integrity; workflow.py hash checks reduce but do not prevent tampering with state.json itself.",
        })
    return risks


def run_workflow_regression_tests(script_dir: Path):
    """Dynamically discover and run test_workflow.py without assuming a fixed test count."""
    started = iso_now()
    info = {
        "requested": True,
        "started_at": started,
        "status": "not_run",
        "tests_run": 0,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "ok": False,
        "details": [],
    }
    try:
        sys.dont_write_bytecode = True
        loader = unittest.defaultTestLoader
        suite = loader.discover(str(script_dir), pattern="test_workflow.py")
        result = unittest.TestResult()
        suite.run(result)
        info.update({
            "finished_at": iso_now(),
            "tests_run": result.testsRun,
            "failures": len(result.failures),
            "errors": len(result.errors),
            "skipped": len(result.skipped),
            "ok": bool(result.wasSuccessful() and result.testsRun > 0),
            "status": "passed" if (result.wasSuccessful() and result.testsRun > 0) else "failed",
        })
        for case, tb in result.failures + result.errors:
            info["details"].append({"test": str(case), "traceback_tail": tb.splitlines()[-3:]})
        if result.testsRun == 0:
            info["note"] = "no tests discovered (must not be treated as pass)"
    except Exception as exc:
        info.update({"finished_at": iso_now(), "status": "error", "error": f"{type(exc).__name__}: {exc}"})
    return info


def safe_output_base(output_dir: Path, stem: str):
    output_dir.mkdir(parents=True, exist_ok=True)
    candidate = output_dir / stem
    json_path = candidate.with_suffix(".json")
    md_path = candidate.with_suffix(".md")
    if not json_path.exists() and not md_path.exists():
        return candidate
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for n in range(1, 1000):
        suffix = f"-{timestamp}" if n == 1 else f"-{timestamp}-{n}"
        candidate = output_dir / f"{stem}{suffix}"
        json_path = candidate.with_suffix(".json")
        md_path = candidate.with_suffix(".md")
        if not json_path.exists() and not md_path.exists():
            return candidate
    raise RuntimeError("unable to allocate unique report filename")


def render_markdown(report: dict) -> str:
    summary = report.get("summary", {})
    lines = [
        "# gap-analysis verify_agents 检查报告",
        "",
        f"- 生成时间：{report.get('generated_at')}",
        f"- Python：{report.get('python_version')}",
        f"- OpenCode 版本：{report.get('opencode_version')}",
        f"- 验证模式：{report.get('verification_mode')}",
        f"- 项目：{report.get('project', {}).get('identifier')}（{report.get('project', {}).get('root')}）",
        f"- 状态：{report.get('status')}",
        f"- 检查统计：总计 {summary.get('total')}，通过 {summary.get('passed')}，失败 {summary.get('failed')}，错误 {summary.get('errors')}，跳过 {summary.get('skipped')}，未运行时验证 {summary.get('unverified_runtime')}",
        "",
        "> 说明：权限判断均为 CLI 有效规则或源声明的静态模拟，不等于真实运行时拦截验证。ask 不视为 allow；未匹配与解析失败单独区分。",
        "",
        "## 检查分类统计",
        "",
        "| 类别 | 总数 | 通过 | 失败 | 跳过 |",
        "|---|---:|---:|---:|---:|",
    ]
    for cat, stats in sorted(report.get("category_summary", {}).items()):
        lines.append(f"| {cat} | {stats.get('total', 0)} | {stats.get('passed', 0)} | {stats.get('failed', 0)} | {stats.get('skipped', 0)} |")
    lines += ["", "## 目标 Agent 权限矩阵（静态模拟摘要）", "",
              "| Agent | mode | 规则数 | read | edit | shell | 联网 | Zotero | Skill | 子Agent调度 |",
              "|---|---|---:|---|---|---|---|---|---|---|"]
    for row in report.get("permission_matrix", []):
        lines.append("| " + " | ".join(str(row.get(k, "")) for k in ("agent", "mode", "rule_count", "read", "edit", "shell", "network", "zotero", "skill", "dispatch")) + " |")
    failures = [c for c in report.get("checks", []) if not c.get("passed") and not c.get("skipped")]
    lines += ["", "## 失败检查", ""]
    if failures:
        for c in failures[:80]:
            lines.append(f"- [{c.get('category')}] {c.get('agent') or '-'}：{c.get('description')}（期望 {c.get('expected')}，实际 {c.get('actual')}）")
        if len(failures) > 80:
            lines.append(f"- ……其余 {len(failures) - 80} 项见 JSON")
    else:
        lines.append("- 无")
    lines += ["", "## 重要文件 SHA256", ""]
    for path, digest in report.get("file_hashes", {}).items():
        lines.append(f"- `{path}`：`{digest}`")
    lines += ["", "## 已知科研审批完整性风险", ""]
    for risk in report.get("known_risks", []):
        lines.append(f"- [{risk.get('severity')}] {risk.get('agent')} 可直接编辑 `{risk.get('resource')}`（实际模拟：{risk.get('actual_decision')}）：{risk.get('note')}")
    lines += ["", "## 回归测试", "", f"- 状态：{report.get('regression_tests', {}).get('status')}；发现并运行：{report.get('regression_tests', {}).get('tests_run')}；失败：{report.get('regression_tests', {}).get('failures')}；错误：{report.get('regression_tests', {}).get('errors')}"]
    lines += ["", "## 验证限制", ""]
    lines += ["- " + x for x in report.get("limitations", [])]
    if report.get("warnings"):
        lines += ["", "## 警告", ""] + ["- " + w for w in report["warnings"]]
    return "\n".join(lines) + "\n"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="verify_agents.py",
        description="验证 gap-analysis 五个 OpenCode V2 Agent 的角色、权限与科研协议边界（默认实时读取 CLI）。",
        epilog="退出码：0 通过；1 角色/权限/协议校验失败；2 环境、参数、输入或配置解析错误。",
    )
    parser.add_argument("--project-root", help="项目根目录；默认依据脚本位置自动定位。")
    parser.add_argument("--output-dir", help="报告输出目录（默认 <project-root>/agent-verification-output；不会覆盖已有文件）。")
    parser.add_argument("--static-only", action="store_true", help="只检查 Agent 源文件/YAML/静态规则，不调用 OpenCode CLI。")
    parser.add_argument("--agents-json", help="读取已保存的 `opencode debug agents --standalone` JSON 输出，不调用 CLI。")
    parser.add_argument("--run-tests", action="store_true", help="额外运行同目录 test_workflow.py 离线回归测试（动态发现数量）。")
    parser.add_argument("--compare-backup", help="可选：历史备份目录或 manifest 路径，用于只读对照（缺失不崩溃）。")
    parser.add_argument("--no-write", action="store_true", help="只在终端输出完整 JSON 结果，不创建任何报告文件。")
    parser.add_argument("--opencode-bin", help="可选：显式指定 opencode 可执行文件（默认自动从 PATH/常见安装位置定位）。")
    parser.add_argument("--cli-timeout", type=float, default=30.0, help="CLI 调用超时秒数（默认 30）。")
    args = parser.parse_args(argv)
    if args.static_only and args.agents_json:
        parser.error("--static-only 与 --agents-json 不能同时使用（请选择静态源检查或离线JSON验证）。")
    if args.no_write and args.output_dir:
        parser.error("--no-write 与 --output-dir 不能同时使用。")
    if args.cli_timeout <= 0:
        parser.error("--cli-timeout 必须大于 0。")
    return parser, args


def build_report(args, project_root: Path, source: dict, collector: CheckCollector, extra: dict):
    checks = collector.checks
    failed = [c for c in checks if not c["passed"] and not c["skipped"]]
    skipped = [c for c in checks if c["skipped"]]
    errors = extra.get("errors", [])
    summary = {
        "total": len(checks),
        "passed": sum(1 for c in checks if c["passed"] and not c["skipped"]),
        "failed": len(failed),
        "errors": len(errors),
        "skipped": len(skipped),
        "unverified_runtime": sum(1 for c in checks if not c.get("runtime_verified") and not c.get("skipped")),
        "all_required_passed": len(failed) == 0 and len(errors) == 0,
    }
    cat = {}
    for c in checks:
        item = cat.setdefault(c["category"], {"total": 0, "passed": 0, "failed": 0, "skipped": 0})
        item["total"] += 1
        if c.get("skipped"):
            item["skipped"] += 1
        elif c["passed"]:
            item["passed"] += 1
        else:
            item["failed"] += 1
    if errors:
        status = "error"
    elif failed:
        status = "failed"
    else:
        status = "passed"
    project_id = sha256_bytes(str(project_root.resolve()).encode("utf-8"))[:12]
    return {
        "tool": TOOL_NAME,
        "schema_version": SCHEMA_VERSION,
        "generated_at": iso_now(),
        "python_version": platform.python_version(),
        "opencode_version": extra.get("opencode_version", "not_checked"),
        "verification_mode": extra.get("verification_mode"),
        "cli_command": extra.get("cli_command"),
        "cli_status": extra.get("cli_status"),
        "project": {"root": str(project_root.resolve()), "identifier": project_id},
        "target_agent_ids": TARGET_IDS,
        "discovered_agent_count": extra.get("discovered_agent_count"),
        "gap_analysis_discovered_ids": extra.get("gap_analysis_discovered_ids"),
        "target_agents": extra.get("target_agents", {}),
        "permission_matrix": extra.get("permission_matrix", []),
        "checks": checks,
        "category_summary": cat,
        "summary": summary,
        "status": status,
        "errors": errors,
        "warnings": extra.get("warnings", []),
        "file_hashes": {aid: (source.get(aid) or {}).get("sha256") for aid in TARGET_IDS},
        "regression_tests": extra.get("regression_tests", {"requested": bool(args.run_tests), "status": "not_run"}),
        "backup_comparison": extra.get("backup_comparison", {"status": "not_requested"}),
        "known_risks": extra.get("known_risks", []),
        "limitations": [
            "权限检查是规则级静态模拟（最后匹配规则生效、* 与 ? 通配、路径动作反斜杠归一化并按平台处理大小写），不是真实运行时拦截验证。",
            "glob/grep/list 与 read 的运行时联动、工具内部行为、MCP 服务可用性、Skill 实际加载均未验证。",
            "Zotero 工具只做权限规则检查，未访问 Zotero 数据库或启动 MCP。",
            "run-tests 仅运行本地 test_workflow.py 离线测试，不等同于 Agent 运行时权限验证。",
            "`--static-only` 只解析源声明规则，不检查 CLI 继承合并后的有效规则；CLI 模式与保存 JSON 模式使用有效规则。",
        ],
        "audit_scribe_risk_note": "audit-scribe 当前可编辑 gap-analysis/state.json、memory/decisions.md、memory/gap-decisions.json 等审批记录文件；权限层不能验证人类真实裁决或防止直接改写，属于 P1 科研审批完整性风险（本程序只报告，不修改配置）。",
    }


def main(argv=None):
    parser, args = parse_args(argv)
    if yaml is None:
        print("ERROR: PyYAML 未安装，无法解析 Agent frontmatter（需要 PyYAML）。", file=sys.stderr)
        return 2
    if args.project_root:
        project_root = Path(args.project_root).expanduser()
        if not project_root.is_absolute():
            project_root = (Path.cwd() / project_root).resolve()
        else:
            project_root = project_root.resolve()
    else:
        project_root = detect_project_root()
    if project_root is None or not project_root.is_dir():
        print(f"ERROR: 无法定位项目根目录：{project_root}", file=sys.stderr)
        return 2
    if args.output_dir:
        out_candidate = Path(args.output_dir).expanduser()
        if out_candidate.exists() and not out_candidate.is_dir():
            print(f"ERROR: --output-dir 指向文件而非目录：{out_candidate}", file=sys.stderr)
            return 2
    if args.agents_json:
        json_path = Path(args.agents_json).expanduser()
        if not json_path.is_absolute():
            json_path = (Path.cwd() / json_path).resolve()
        if not json_path.is_file():
            print(f"ERROR: --agents-json 文件不存在：{json_path}", file=sys.stderr)
            return 2

    collector = CheckCollector()
    warnings = []
    errors = []
    extra = {"warnings": warnings, "errors": errors}
    source = analyze_source_agents(project_root, collector)
    add_protocol_checks(source, collector)

    mode = "static_source" if args.static_only else "saved_cli_json" if args.agents_json else "live_cli"
    extra["verification_mode"] = mode
    extra["opencode_version"] = "not_checked_static_mode" if args.static_only else "not_checked_offline_json"
    effective_rules = {}
    effective_modes = {}
    discovery = {"agent_count": None, "gap_analysis_ids": [], "duplicates": []}
    effective_schema_level = "source_rules_static_simulation"

    if mode == "static_source":
        for aid in TARGET_IDS:
            rec = source.get(aid) or {}
            effective_rules[aid] = rec.get("permissions")
            effective_modes[aid] = rec.get("mode")
        collector.add("cli_discovery", "OpenCode CLI discovery checks (skipped in --static-only mode)", True,
                      expected="not required in static mode", actual="skipped", skipped=True,
                      detail="CLI was not invoked in --static-only mode", level="static_mode")
        effective_schema_level = "source_rules_static_simulation"
    else:
        raw_obj = None
        if mode == "saved_cli_json":
            try:
                raw_obj = json.loads(json_path.read_text(encoding="utf-8-sig"))
                collector.add("cli_discovery", "saved --agents-json parsed as JSON", True,
                              expected="valid JSON", actual="ok", level="offline_json_input")
            except Exception as exc:
                errors.append(f"invalid JSON in --agents-json: {type(exc).__name__}: {exc}")
                collector.add("cli_discovery", "saved --agents-json parsed as JSON", False,
                              expected="valid JSON", actual=f"{type(exc).__name__}: {exc}", level="offline_json_input")
            extra["cli_status"] = {"mode": "saved_cli_json", "path": str(json_path)}
            extra["opencode_version"] = "not_checked_offline_json"
        else:
            opencode_bin = locate_opencode(args.opencode_bin)
            if opencode_bin is None:
                msg = "OpenCode 可执行文件未找到（PATH 与常见安装位置均无 opencode）；可检查 PATH 或用 --opencode-bin 指定。"
                errors.append(msg)
                collector.add("cli_discovery", "OpenCode executable located", False,
                              expected="found", actual="not found", detail=msg, level="cli_environment")
                extra["cli_status"] = {"mode": "live_cli", "binary": None, "error": msg}
            else:
                version_run = run_cli(opencode_bin, ["--version"], args.cli_timeout, project_root)
                if version_run["returncode"] == 0 and version_run["stdout"].strip():
                    extra["opencode_version"] = version_run["stdout"].strip().splitlines()[0][:120]
                else:
                    warnings.append("opencode --version failed or empty; version recorded as unknown")
                run = run_cli(opencode_bin, ["debug", "agents", "--standalone"], args.cli_timeout, project_root)
                extra["cli_command"] = run["argv"]
                extra["cli_status"] = {
                    "mode": "live_cli",
                    "binary": str(opencode_bin),
                    "returncode": run["returncode"],
                    "timeout": run["timeout"],
                    "error": run["error"],
                    "stderr_bytes": len(run["stderr"].encode("utf-8", errors="replace")),
                    "stderr_preview": run["stderr"].strip()[:500],
                }
                collector.add("cli_discovery", "opencode debug agents --standalone exited 0",
                              run["returncode"] == 0 and not run["timeout"] and run["error"] is None,
                              expected=0, actual=run["returncode"] if run["returncode"] is not None else (run["error"] or "timeout"),
                              detail={"timeout": run["timeout"], "error": run["error"]}, level="cli_execution")
                if run["timeout"]:
                    errors.append(f"OpenCode CLI timeout after {args.cli_timeout}s")
                elif run["error"]:
                    errors.append(f"OpenCode CLI execution error: {run['error']}")
                elif run["returncode"] != 0:
                    errors.append(f"OpenCode CLI exited with code {run['returncode']}: {run['stderr'].strip()[:300]}")
                elif not run["stdout"].strip():
                    errors.append("OpenCode CLI stdout is empty")
                else:
                    try:
                        raw_obj = json.loads(run["stdout"])
                        collector.add("cli_discovery", "opencode stdout parsed as JSON", True,
                                      expected="valid JSON array", actual=f"{type(raw_obj).__name__}", level="cli_parsed")
                    except Exception as exc:
                        errors.append(f"opencode stdout is not valid JSON: {type(exc).__name__}: {exc}")
                        collector.add("cli_discovery", "opencode stdout parsed as JSON", False,
                                      expected="valid JSON array", actual=f"{type(exc).__name__}: {exc}", level="cli_parsed")
        if raw_obj is not None:
            eff_rules, eff_modes, discovery, parse_errors, _, non_target_count = inspect_effective_data(raw_obj, mode)
            extra["discovered_agent_count"] = discovery.get("agent_count")
            extra["gap_analysis_discovered_ids"] = discovery.get("gap_analysis_ids")
            if parse_errors:
                errors.extend(parse_errors)
                collector.add("cli_config_parse", "effective CLI permissions structure valid", False,
                              expected="valid permissions arrays", actual=parse_errors[:20], level="cli_config")
            else:
                collector.add("cli_config_parse", "effective CLI permissions structure valid", True,
                              expected="valid permissions arrays", actual="ok", level="cli_config")
            for aid in TARGET_IDS:
                if aid in eff_rules:
                    effective_rules[aid] = eff_rules[aid]
                    effective_modes[aid] = eff_modes.get(aid)
                else:
                    effective_rules[aid] = None
                    effective_modes[aid] = None
            # discovery checks
            found_ids = set(eff_rules.keys()) & set(TARGET_IDS)
            collector.add("cli_discovery", "all five target gap-analysis agents present", set(TARGET_IDS).issubset(eff_rules.keys()),
                          expected=TARGET_IDS, actual=sorted(eff_rules.keys()), level="cli_parsed")
            collector.add("cli_discovery", "no duplicate agent IDs", len(discovery.get("duplicates", [])) == 0,
                          expected=[], actual=discovery.get("duplicates", []), level="cli_parsed")
            collector.add("cli_discovery", "gap-analysis discovered id set equals expected five",
                          set(discovery.get("gap_analysis_ids", [])) == set(TARGET_IDS),
                          expected=sorted(TARGET_IDS), actual=discovery.get("gap_analysis_ids", []), level="cli_parsed")
            modes_list = [effective_modes.get(aid) for aid in TARGET_IDS]
            collector.add("cli_discovery", "exactly one primary and four subagents among five targets",
                          modes_list.count("primary") == 1 and modes_list.count("subagent") == 4,
                          expected={"primary": 1, "subagent": 4},
                          actual={"primary": modes_list.count("primary"), "subagent": modes_list.count("subagent")},
                          level="cli_parsed")
            for aid in TARGET_IDS:
                exp_mode = EXPECTED_MODES[aid]
                collector.add("cli_discovery", f"{aid} mode is {exp_mode}",
                              effective_modes.get(aid) == exp_mode, expected=exp_mode,
                              actual=effective_modes.get(aid), agent=aid, level="cli_parsed")
                # effective default-deny inheritance check
                eff, idx, rule, norm = decide(effective_rules.get(aid), "totally_unknown_tool", "*")
                collector.add("effective_inheritance", f"{aid} effective rules deny unknown action (default allow overridden)",
                              eff == "deny", expected="deny", actual=eff, agent=aid,
                              detail={"matched_rule": rule, "matched_index": idx},
                              level="cli_effective_static_simulation")
        effective_schema_level = "cli_effective_static_simulation" if mode == "live_cli" else "saved_cli_effective_static_simulation"

    # Permission checks use effective rules for CLI/JSON modes, source rules for static mode.
    add_permission_checks(effective_rules, collector, effective_schema_level)

    # Known-risk observations (not failures; explicitly reported).
    extra["known_risks"] = add_known_risks(effective_rules)

    # Target agent summary + permission matrix
    target_agents = {}
    matrix = []
    for aid in TARGET_IDS:
        rec = source.get(aid) or {}
        rules = effective_rules.get(aid)
        mode_val = effective_modes.get(aid) if mode != "static_source" else rec.get("mode")
        target_agents[aid] = {
            "mode": mode_val,
            "source_file": rec.get("source_file"),
            "source_sha256": rec.get("sha256"),
            "rule_count": len(rules) if isinstance(rules, list) else None,
            "rules": rules,
        }
        def dec(action, res):
            return decide(rules, action, res)[0]
        matrix.append({
            "agent": aid,
            "mode": mode_val,
            "rule_count": len(rules) if isinstance(rules, list) else None,
            "read": dec("read", "review/90-final.md"),
            "edit": dec("edit", "gap-analysis/PROGRESS.md"),
            "shell": dec("shell", "ls"),
            "network": dec("websearch", "query") + "/" + dec("webfetch", "https://example.org"),
            "zotero": dec("zotero_zotero_search_items", "*") + "/write:" + dec("zotero_zotero_update_item", "*"),
            "skill": dec("skill", "gap-analysis"),
            "dispatch": dec("subagent", "gap-analysis/gap-extractor") if aid == "gap-analysis/orchestrator" else dec("subagent", "gap-analysis/gap-extractor"),
        })
    extra["target_agents"] = target_agents
    extra["permission_matrix"] = matrix

    # Optional backup comparison
    extra["backup_comparison"] = compare_backup(project_root, args.compare_backup, source, collector)

    # Optional workflow regression tests
    if args.run_tests:
        reg = run_workflow_regression_tests(Path(__file__).resolve().parent)
        collector.add("regression_tests", "test_workflow.py discovered and passed (dynamic count)",
                      reg.get("status") == "passed" and reg.get("tests_run", 0) > 0,
                      expected="tests_run>0 and no failures/errors",
                      actual={"status": reg.get("status"), "tests_run": reg.get("tests_run"),
                              "failures": reg.get("failures"), "errors": reg.get("errors")},
                      detail=reg, level="unittest_offline")
        extra["regression_tests"] = reg
    else:
        extra["regression_tests"] = {"requested": False, "status": "not_run", "tests_run": 0,
                                     "note": "未使用 --run-tests；未运行的回归测试不计为通过"}

    report = build_report(args, project_root, source, collector, extra)

    if args.no_write:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if args.output_dir:
            out_dir = Path(args.output_dir).expanduser()
            if not out_dir.is_absolute():
                out_dir = (Path.cwd() / out_dir).resolve()
        else:
            out_dir = project_root / "agent-verification-output"
        try:
            base = safe_output_base(out_dir, "agent-config-check")
            json_path = base.with_suffix(".json")
            md_path = base.with_suffix(".md")
            json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            md_path.write_text(render_markdown(report), encoding="utf-8")
            report["report_paths"] = {"json": str(json_path), "markdown": str(md_path)}
        except Exception as exc:
            print(f"ERROR: 无法写入报告：{type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
        print(json.dumps({
            "status": report["status"],
            "verification_mode": report["verification_mode"],
            "summary": report["summary"],
            "report_paths": report.get("report_paths"),
            "failed_checks": [c["description"] for c in report["checks"] if not c["passed"] and not c["skipped"]][:20],
        }, ensure_ascii=False))

    if report["status"] == "error":
        return 2
    if report["status"] == "failed":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
