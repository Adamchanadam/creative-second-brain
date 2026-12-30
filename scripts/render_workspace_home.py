"""Render the existing portable daily-home template with the chosen display name."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime" / "workspace" / "tools"))
from command_rules import is_menu_command
from workspace_home_renderer import render_result as render_portable_home


def public_entries() -> list[dict[str, str]]:
    registry = json.loads((ROOT / "spec" / "command-registry.json").read_text(encoding="utf-8"))["commands"]
    # The skill name comes from the inventory only: it need not be "brain-" plus the command key.
    inventory = json.loads((ROOT / "spec" / "package-inventory.json").read_text(encoding="utf-8"))
    named = {item["command"]: item["skill"] for item in inventory["daily_entry_contract"]["managed_entries"]}
    skills = {
        name: named[name]
        for name, definition in registry.items()
        if isinstance(definition, dict)
        and isinstance(definition.get("menu_order"), int)
        and is_menu_command(definition)
    }
    if not skills:
        raise ValueError("public command registry has no daily entries")
    rows: list[dict[str, str]] = []
    for name, skill in sorted(skills.items(), key=lambda item: registry[item[0]]["menu_order"]):
        definition = registry[name]
        rows.append({"key": name, "skill": skill, "home_title": str(definition["home_title"]),
                     "purpose": str(definition["purpose"]), "host_prompt": str(definition["host_prompt"])})
    return rows


def render(*, runtime: Path, workspace: Path, vault_rel: str, display_name: str, package_version: str) -> dict:
    return render_portable_home(runtime=runtime, workspace=workspace, vault_rel=vault_rel,
                                display_name=display_name, package_version=package_version,
                                entries=public_entries())
