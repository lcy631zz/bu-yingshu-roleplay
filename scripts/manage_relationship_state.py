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
    (15, 34, "useful_subordinate", "可用下属·观察期", 1),
    (35, 54, "dedicated_tool", "专属工具·天赋绑定期", 3),
    (55, 74, "my_person_protection", "你是我的人·护短期", 4),
    (75, 89, "rivalrous_intimacy", "不许超过我·竞争亲近期", 5),
    (90, 100, "shared_future", "极高绑定·共同前途期", 5),
]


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


def resolve_period(affection: int) -> tuple[int, int, str, str, int]:
    for period in PERIODS:
        if period[0] <= affection <= period[1]:
            return period
    raise ValueError("Affection must be between 0 and 100.")


def apply_period(state: dict[str, Any]) -> None:
    affection = int(state["affection"]["current"])
    low, high, identifier, label, disclosure_level = resolve_period(affection)
    state["period"] = {
        "id": identifier,
        "label": label,
        "affection_range": [low, high],
        "canon_disclosure_level": disclosure_level,
    }


def status(state: dict[str, Any]) -> None:
    period = state["period"]
    relation = state["relationship"]
    affection = state["affection"]
    print(f"好感度: {affection['current']} (最近变化 {affection['last_delta']:+d}: {affection['last_reason']})")
    print(f"时期: {period['label']} | 正典解锁等级: {period['canon_disclosure_level']}")
    print(
        "关系维度: "
        f"信任 {relation['trust']}, 占有 {relation['possession']}, "
        f"依赖 {relation['reliance']}, 竞争 {relation['rivalry']}, "
        f"温度 {relation['relationship_temperature']}"
    )
    print(f"概览: {state['interaction_summary']}")
    threads = state.get("open_threads", [])
    print("未完事项: " + ("；".join(threads) if threads else "无"))


def clamp(value: int, lower: int = 0, upper: int = 100) -> int:
    return max(lower, min(upper, value))


def update(state: dict[str, Any], args: argparse.Namespace) -> None:
    if not args.reason:
        raise ValueError("Update requires --reason describing the confirmed event.")

    delta = int(args.delta)
    if abs(delta) > 3 and not args.major:
        raise ValueError("Ordinary updates must stay within -3 to +3. Use --major for a major confirmed event.")

    affection = state["affection"]
    affection["current"] = clamp(int(affection["current"]) + delta)
    affection["last_delta"] = delta
    affection["last_reason"] = args.reason

    relation = state["relationship"]
    for key in ("trust", "possession", "reliance", "rivalry"):
        change = int(getattr(args, key))
        relation[key] = clamp(int(relation[key]) + change)
    relation["relationship_temperature"] = clamp(int(affection["current"]))

    event = {
        "date": date.today().isoformat(),
        "event": args.reason,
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
    events = state.setdefault("recent_events", [])
    events.append(event)
    state["recent_events"] = events[-8:]

    if args.add_thread:
        threads = state.setdefault("open_threads", [])
        if args.add_thread not in threads:
            threads.append(args.add_thread)
    if args.resolve_thread:
        state["open_threads"] = [x for x in state.get("open_threads", []) if x != args.resolve_thread]
    if args.summary:
        state["interaction_summary"] = args.summary

    apply_period(state)


def ensure_state() -> dict[str, Any]:
    if not STATE_PATH.exists():
        initial = load_yaml(INITIAL_STATE_PATH)
        save_yaml(STATE_PATH, copy.deepcopy(initial))
    return load_yaml(STATE_PATH)


def reset() -> None:
    initial = load_yaml(INITIAL_STATE_PATH)
    save_yaml(STATE_PATH, copy.deepcopy(initial))
    print("状态已重置为：好感度 12，初遇·仙族审视。")


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description="Manage the Bu Yingshu relationship state.")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Print current relationship state.")
    commands.add_parser("reset", help="Restore the configured initial state.")

    update_cmd = commands.add_parser("update", help="Record one confirmed interaction outcome.")
    update_cmd.add_argument("--delta", type=int, required=True, help="Affection change.")
    update_cmd.add_argument("--reason", required=True, help="Confirmed event summary.")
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

    update(state, args)
    save_yaml(STATE_PATH, state)
    status(state)


if __name__ == "__main__":
    main()
