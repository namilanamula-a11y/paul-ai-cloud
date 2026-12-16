"""Scheduler: run commands on a cron schedule.

Two layers work together:
- GitHub Actions `schedule:` wakes PAUL up in the cloud (free).
- This module decides which tasks in config/tasks.json are due, using
  standard 5-field cron expressions (minute hour day month weekday, UTC).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class ScheduledTask:
    name: str
    cron: str
    command: str
    enabled: bool = True
    url: str = ""
    mode: str = "auto"


def load_tasks(path: Path) -> list[ScheduledTask]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [ScheduledTask(name=t["name"], cron=t["cron"], command=t["command"],
                          enabled=bool(t.get("enabled", True)),
                          url=str(t.get("url", "")),
                          mode=str(t.get("mode", "auto")))
            for t in raw.get("tasks", [])]


def _field_matches(field: str, value: int, low: int, high: int) -> bool:
    for part in field.split(","):
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            step = int(step_s)
        if part == "*":
            start, end = low, high
        elif "-" in part:
            start_s, end_s = part.split("-", 1)
            start, end = int(start_s), int(end_s)
        else:
            start = end = int(part)
        if start <= value <= end and (value - start) % step == 0:
            return True
    return False


def cron_matches(expression: str, moment: datetime) -> bool:
    fields = expression.split()
    if len(fields) != 5:
        raise ValueError(f"Ekspresi cron harus 5 kolom: {expression!r}")
    minute, hour, day, month, weekday = fields
    # cron weekday: 0/7 = Sunday .. 6 = Saturday; Python: Monday=0..Sunday=6
    cron_weekday = (moment.weekday() + 1) % 7
    return (
        _field_matches(minute, moment.minute, 0, 59)
        and _field_matches(hour, moment.hour, 0, 23)
        and _field_matches(day, moment.day, 1, 31)
        and _field_matches(month, moment.month, 1, 12)
        and (_field_matches(weekday, cron_weekday, 0, 7)
             or (cron_weekday == 0 and _field_matches(weekday, 7, 0, 7)))
    )


def due_tasks(tasks: list[ScheduledTask],
              moment: datetime | None = None) -> list[ScheduledTask]:
    moment = moment or datetime.now(timezone.utc)
    return [t for t in tasks if t.enabled and cron_matches(t.cron, moment)]
