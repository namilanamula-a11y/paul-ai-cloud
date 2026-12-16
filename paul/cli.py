"""Command-line interface — also what GitHub Actions runs in the cloud.

Examples:
  python -m paul run "Buka https://example.com dan ringkas isinya"
  python -m paul plan "Cek https://example.com"
  python -m paul schedule --once
  python -m paul history
  python -m paul resume <job_id>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import Config
from .memory import Memory
from .planner import MODES, make_plan
from .runner import Runner, setup_logging
from .scheduler import due_tasks, load_tasks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="paul", description="PAUL AI Cloud")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Jalankan satu perintah")
    p_run.add_argument("text", help="Instruksi bahasa alami (bebas)")
    p_run.add_argument("--url", default="",
                       help="URL situs target (menimpa URL di dalam instruksi)")
    p_run.add_argument("--mode", default="auto", choices=MODES,
                       help="Mode kerja: auto/ringkas/tautan/screenshot/lengkap")

    p_plan = sub.add_parser("plan", help="Tampilkan rencana tanpa menjalankan")
    p_plan.add_argument("text")
    p_plan.add_argument("--url", default="")
    p_plan.add_argument("--mode", default="auto", choices=MODES)

    p_sched = sub.add_parser("schedule", help="Jalankan tugas terjadwal yang jatuh tempo")
    p_sched.add_argument("--once", action="store_true",
                         help="Periksa sekali lalu keluar (mode GitHub Actions)")
    p_sched.add_argument("--tasks", default="config/tasks.json")

    p_hist = sub.add_parser("history", help="Riwayat pekerjaan dari memori")
    p_hist.add_argument("--limit", type=int, default=20)

    p_resume = sub.add_parser("resume", help="Lanjutkan job yang terputus")
    p_resume.add_argument("job_id")

    args = parser.parse_args(argv)
    config = Config.from_env()
    setup_logging(config.data_dir / "paul.log")

    if args.command == "plan":
        print(json.dumps(make_plan(args.text, config, url=args.url,
                                   mode=args.mode).to_dict(),
                         ensure_ascii=False, indent=2))
        return 0

    if args.command == "history":
        memory = Memory(config.data_dir / "paul.db")
        print(json.dumps(memory.history(args.limit), ensure_ascii=False, indent=2))
        return 0

    runner = Runner(config)
    if args.command == "run":
        outcome = runner.run(args.text, url=args.url, mode=args.mode)
        print(json.dumps(outcome, ensure_ascii=False, indent=2))
        return 0 if outcome["status"] == "completed" else 1

    if args.command == "resume":
        outcome = runner.resume(args.job_id)
        print(json.dumps(outcome, ensure_ascii=False, indent=2))
        return 0 if outcome["status"] == "completed" else 1

    if args.command == "schedule":
        tasks = due_tasks(load_tasks(Path(args.tasks)))
        if not tasks:
            print("Tidak ada tugas terjadwal yang jatuh tempo saat ini.")
            return 0
        exit_code = 0
        for task in tasks:
            print(f"Menjalankan tugas terjadwal: {task.name}")
            outcome = runner.run(task.command, url=task.url, mode=task.mode)
            if outcome["status"] != "completed":
                exit_code = 1
        return exit_code

    return 2


if __name__ == "__main__":
    sys.exit(main())
