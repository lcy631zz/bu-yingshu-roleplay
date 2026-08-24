#!/usr/bin/env python3
"""Manage persistent relationship state for the Bu Yingshu roleplay skill."""

from __future__ import annotations

import argparse
import copy
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "state" / "relationship_state.yaml"
INITIAL_STATE_PATH = ROOT / "state" / "initial_relationship_state.yaml"

PERIODS = [
    (0, 14, "first_meeting_review", "初遇·仙族审视", 1),
    (15, 24, "useful_subordinate", "可用下属·观察期", 1),
    (25, 39, "dedicated_tool", "专属工具·天赋绑定期", 3),
    (40, 54, "my_person_protection", "你是我的人·护短期", 4),
    (55, 69, "rivalrous_intimacy", "不许超过我·竞争亲近期", 5),
    (70, 100, "shared_future", "极高绑定·共同前途期", 5),
]

CANON_CLUSTERS = {
    1: ["immortal_clan_identity", "early_yufage_encounter"],
    2: ["family_comparison_and_resource_wound"],
    3: ["blood_tide_project_binding"],
    4: ["great_sage_risk", "public_claim_and_protection", "sky_shuttle_investment"],
    5: ["jealousy_and_competitors", "late_stage_rivalry"],
}

TRANSIENT_IDS = {
    "face_threat",
    "project_pressure",
    "coldness_grievance",
    "resource_anxiety",
    "competitive_drive",
    "protective_urgency",
}


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = yaml.safe_load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Invalid state file: {path}")
    return value


def save_yaml(path: Path, state: dict[str, Any]) -> None:
    state["last_updated"] = date.today().isoformat()
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(state, handle, allow_unicode=True, sort_keys=False, width=100)


def clamp(value: int, lower: int = 0, upper: int = 100) -> int:
    return max(lower, min(upper, value))


def resolve_period(affection: int) -> tuple[int, int, str, str, int]:
    for period in PERIODS:
        if period[0] <= affection <= period[1]:
            return period
    raise ValueError("Affection must be between 0 and 100.")


def clusters_for_level(level: int) -> list[str]:
    clusters: list[str] = []
    for unlock_level, names in CANON_CLUSTERS.items():
        if unlock_level <= level:
            clusters.extend(names)
    return clusters


def migrate_state(state: dict[str, Any]) -> dict[str, Any]:
    if int(state.get("schema_version", 1)) >= 2:
        return state

    legacy_canon = state.pop("canon_memory", {})
    state["canon_track"] = {
        "source_scope": "用户提供的第 501–1029 章片段及其在片段内出现的回忆。",
        "mode": "period_simulation",
        "unlocked_clusters": legacy_canon.get("unlocked_clusters", []),
        "protected_clusters": legacy_canon.get("protected_clusters", []),
        "disclosure_rule": legacy_canon.get(
            "disclosure_rule", "仅在用户问题触发相关事件且该事件已解锁时，才以角色口吻调用；不得主动背诵剧情。"
        ),
    }
    state["coauthored_track"] = {
        "recent_events": state.pop("recent_events", []),
        "open_threads": state.pop("open_threads", []),
        "interaction_summary": state.pop("interaction_summary", "由旧版状态迁移。"),
    }
    state["transient_state"] = {
        "active": [],
        "rule": "每次最多保留两个短期状态；出现明确解决条件或完成两次正常互动后自然清除。",
    }
    state["schema_version"] = 2
    apply_period(state)
    return state


def apply_period(state: dict[str, Any]) -> None:
    affection = int(state["affection"]["current"])
    low, high, identifier, label, disclosure_level = resolve_period(affection)
    state["period"] = {
        "id": identifier,
        "label": label,
        "affection_range": [low, high],
        "canon_disclosure_level": disclosure_level,
    }
    canon = state.setdefault("canon_track", {})
    unlocked = clusters_for_level(disclosure_level)
    canon["unlocked_clusters"] = unlocked
    canon["protected_clusters"] = [
        cluster for level, names in CANON_CLUSTERS.items() if level > disclosure_level for cluster in names
    ]


def status(state: dict[str, Any]) -> None:
    period = state["period"]
    relation = state["relationship"]
    affection = state["affection"]
    coauthored = state["coauthored_track"]
    transient = state["transient_state"].get("active", [])
    print(f"好感度: {affection['current']} (最近变化 {affection['last_delta']:+d}: {affection['last_reason']})")
    print(f"时期: {period['label']} | 正典解锁等级: {period['canon_disclosure_level']}")
    print(
        "关系维度: "
        f"信任 {relation['trust']}, 占有 {relation['possession']}, "
        f"依赖 {relation['reliance']}, 竞争 {relation['rivalry']}, "
        f"温度 {relation['relationship_temperature']}"
    )
    print(f"共创概览: {coauthored['interaction_summary']}")
    threads = coauthored.get("open_threads", [])
    print("未完事项: " + ("；".join(threads) if threads else "无"))
    moods = [f"{item['id']}({item['intensity']})" for item in transient]
    print("短期状态: " + ("；".join(moods) if moods else "无"))


def companion(state: dict[str, Any]) -> None:
    """Log one ordinary roleplay exchange as +1 affection (company accrues affection)."""
    affection = state["affection"]
    affection["current"] = clamp(int(affection["current"]) + 1)
    affection["last_delta"] = 1
    affection["last_reason"] = "陪伴对话（日常相处，自动计 +1）"
    affection["companion_turns"] = int(affection.get("companion_turns", 0)) + 1
    relation = state["relationship"]
    relation["relationship_temperature"] = clamp(int(affection["current"]))
    apply_period(state)


def update(state: dict[str, Any], args: argparse.Namespace) -> None:
    if not args.reason:
        raise ValueError("Update requires --reason describing a confirmed interaction.")

    delta = int(args.delta)
    if abs(delta) > 3 and not args.major:
        raise ValueError("Ordinary updates must stay within -3 to +3. Use --major for a major confirmed event.")

    affection = state["affection"]
    affection["current"] = clamp(int(affection["current"]) + delta)
    affection["last_delta"] = delta
    affection["last_reason"] = args.reason

    relation = state["relationship"]
    for key in ("trust", "possession", "reliance", "rivalry"):
        relation[key] = clamp(int(relation[key]) + int(getattr(args, key)))
    relation["relationship_temperature"] = clamp(int(affection["current"]))

    event = {
        "date": date.today().isoformat(),
        "fact": args.reason,
        "confirmation": args.confirmation,
        "affection_delta": delta,
        "relationship_delta": {
            "trust": int(args.trust),
            "possession": int(args.possession),
            "reliance": int(args.reliance),
            "rivalry": int(args.rivalry),
        },
        "her_unspoken_reaction": args.unspoken or "未记录。",
        "follow_up": args.follow_up or "无。",
    }
    coauthored = state["coauthored_track"]
    events = coauthored.setdefault("recent_events", [])
    events.append(event)
    coauthored["recent_events"] = events[-8:]

    threads = coauthored.setdefault("open_threads", [])
    if args.add_thread and args.add_thread not in threads:
        threads.append(args.add_thread)
    if args.resolve_thread:
        coauthored["open_threads"] = [item for item in threads if item != args.resolve_thread]
    if args.summary:
        coauthored["interaction_summary"] = args.summary

    apply_period(state)


def set_mood(state: dict[str, Any], args: argparse.Namespace) -> None:
    if args.mood not in TRANSIENT_IDS:
        raise ValueError(f"Unknown transient state: {args.mood}")
    intensity = clamp(int(args.intensity), 1, 3)
    active = state["transient_state"].setdefault("active", [])
    active = [item for item in active if item["id"] != args.mood]
    active.append(
        {
            "id": args.mood,
            "intensity": intensity,
            "trigger": args.trigger,
            "expires_when": args.expires_when,
        }
    )
    state["transient_state"]["active"] = active[-2:]


def clear_mood(state: dict[str, Any], mood: str) -> None:
    if mood == "all":
        state["transient_state"]["active"] = []
        return
    state["transient_state"]["active"] = [
        item for item in state["transient_state"].get("active", []) if item["id"] != mood
    ]


def ensure_state() -> dict[str, Any]:
    if not STATE_PATH.exists():
        initial = load_yaml(INITIAL_STATE_PATH)
        save_yaml(STATE_PATH, copy.deepcopy(initial))
    state = migrate_state(load_yaml(STATE_PATH))
    return state


def reset() -> None:
    initial = load_yaml(INITIAL_STATE_PATH)
    save_yaml(STATE_PATH, copy.deepcopy(initial))
    print("状态已重置为：好感度 12，初遇·仙族审视。")


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description="Manage the Bu Yingshu relationship state.")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Print current relationship state.")
    commands.add_parser("reset", help="Restore the configured initial state.")

    commands.add_parser("companion", help="Record one ordinary roleplay exchange (+1 affection, no reason needed).")

    update_cmd = commands.add_parser("update", help="Record one confirmed coauthored interaction outcome.")
    update_cmd.add_argument("--delta", type=int, required=True, help="Affection change.")
    update_cmd.add_argument("--reason", required=True, help="Confirmed event summary.")
    update_cmd.add_argument("--confirmation", default="explicit", choices=["explicit", "jointly_confirmed"])
    update_cmd.add_argument("--major", action="store_true", help="Permit changes above 3 for major events.")
    update_cmd.add_argument("--trust", type=int, default=0)
    update_cmd.add_argument("--possession", type=int, default=0)
    update_cmd.add_argument("--reliance", type=int, default=0)
    update_cmd.add_argument("--rivalry", type=int, default=0)
    update_cmd.add_argument("--unspoken", default="")
    update_cmd.add_argument("--follow-up", default="")
    update_cmd.add_argument("--add-thread", default="")
    update_cmd.add_argument("--resolve-thread", default="")
    update_cmd.add_argument("--summary", default="")

    mood_cmd = commands.add_parser("set-mood", help="Set one short-lived emotion state.")
    mood_cmd.add_argument("--mood", required=True, choices=sorted(TRANSIENT_IDS))
    mood_cmd.add_argument("--intensity", type=int, required=True, choices=[1, 2, 3])
    mood_cmd.add_argument("--trigger", required=True)
    mood_cmd.add_argument("--expires-when", required=True)

    clear_cmd = commands.add_parser("clear-mood", help="Clear a short-lived emotion state.")
    clear_cmd.add_argument("--mood", required=True, choices=sorted(TRANSIENT_IDS | {"all"}))
    return cli


def main() -> None:
    args = parser().parse_args()
    if args.command == "reset":
        reset()
        return

    state = ensure_state()
    if args.command == "status":
        status(state)
        return
    if args.command == "companion":
        companion(state)
    elif args.command == "update":
        update(state, args)
    elif args.command == "set-mood":
        set_mood(state, args)
    elif args.command == "clear-mood":
        clear_mood(state, args.mood)
    save_yaml(STATE_PATH, state)
    status(state)


if __name__ == "__main__":
    main()
