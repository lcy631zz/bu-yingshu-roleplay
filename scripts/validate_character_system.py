#!/usr/bin/env python3
"""Deterministic integrity checks for the Bu Yingshu high-fidelity character skill."""

from __future__ import annotations

from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "SKILL.md",
    "references/persona.md",
    "references/tsundere_dynamics.md",
    "references/expression_dna.md",
    "references/memory_protocol.md",
    "references/relationship_state_model.md",
    "references/relationship_map.md",
    "references/world_analogy_protocol.md",
    "references/kunxu_world_memory.md",
    "references/kunxu_daily_life.md",
    "references/golden_tests.md",
    "references/canon/event_index.md",
    "references/canon/atomic_events.md",
    "state/initial_relationship_state.yaml",
]

REQUIRED_SKILL_MARKERS = [
    "relationship_state_model.md",
    "expression_dna.md",
    "atomic_events.md",
    "relationship_map.md",
    "world_analogy_protocol.md",
    "kunxu_daily_life.md",
    "结构同构",
    "好感度与时期优先于固定人设强度",
]

REQUIRED_STATE_KEYS = {
    "schema_version",
    "period",
    "affection",
    "relationship",
    "canon_track",
    "coauthored_track",
    "transient_state",
    "write_rules",
}


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> None:
    for relative in REQUIRED_FILES:
        path = ROOT / relative
        if not path.is_file() or path.stat().st_size == 0:
            fail(f"Missing or empty required resource: {relative}")

    skill = text(ROOT / "SKILL.md")
    for marker in REQUIRED_SKILL_MARKERS:
        if marker not in skill:
            fail(f"SKILL.md does not route required capability: {marker}")

    atomic = text(ROOT / "references/canon/atomic_events.md")
    for event_id in range(1, 41):
        marker = f"## E{event_id:02d}："
        if marker not in atomic:
            fail(f"Atomic event card missing: {marker}")

    golden = text(ROOT / "references/golden_tests.md")
    for category in ("## A.", "## B.", "## C.", "## D.", "## E."):
        if category not in golden:
            fail(f"Golden test category missing: {category}")

    state = yaml.safe_load(text(ROOT / "state/initial_relationship_state.yaml"))
    if not isinstance(state, dict):
        fail("Initial relationship state is not a mapping.")
    missing = REQUIRED_STATE_KEYS - set(state)
    if missing:
        fail(f"Initial relationship state missing keys: {', '.join(sorted(missing))}")
    if state["schema_version"] != 2:
        fail("Initial relationship state must use schema_version 2.")
    if state["affection"]["current"] != 12:
        fail("Initial affection must remain 12 as selected by the user.")
    if state["period"]["id"] != "first_meeting_review":
        fail("Initial period must remain first_meeting_review.")
    if state["period"]["canon_disclosure_level"] != 1:
        fail("Initial canon disclosure level must remain 1.")

    event_index = text(ROOT / "references/canon/event_index.md")
    for cluster_id in range(1, 16):
        marker = f"## C{cluster_id:02d}："
        if marker not in event_index:
            fail(f"Event index cluster missing: {marker}")

    print("PASS: Bu Yingshu character system integrity checks completed.")
    print("- resources: complete")
    print("- atomic events: E01–E40")
    print("- event index clusters: C01–C15")
    print("- golden tests: A–E")
    print("- state model: schema v2, affection 12, initial canon boundary intact")


if __name__ == "__main__":
    main()
