"""Job runner with logging, retries, checkpoints and recovery.

- Every step is logged and checkpointed to data/checkpoints/<job>.json.
- A failed step is retried with backoff (config.max_retries).
- `resume` continues an interrupted job from its last checkpoint instead
  of starting over.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from .browser_agent import BrowserAgent
from .memory import Memory
from .planner import Plan, Step, make_plan
from .reporting import write_report

log = logging.getLogger("paul")

_BROWSER_ACTIONS = {"goto", "extract_text", "extract_links", "screenshot",
                    "click_text", "assert_text_contains"}


def setup_logging(log_file: Path | None = None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


class Runner:
    def __init__(self, config):
        self.config = config
        self.memory = Memory(config.data_dir / "paul.db")
        self.checkpoint_dir = config.data_dir / "checkpoints"

    def _checkpoint(self, job_id: str, plan: Plan, done: int,
                    results: list[dict]) -> None:
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        (self.checkpoint_dir / f"{job_id}.json").write_text(json.dumps(
            {"job_id": job_id, "plan": plan.to_dict(), "done": done,
             "results": results}, ensure_ascii=False), encoding="utf-8")

    def run(self, command: str, url: str = "", mode: str = "auto") -> dict:
        plan = make_plan(command, self.config, url=url, mode=mode)
        job_id = self.memory.start_job(command, plan.to_dict())
        log.info("Job %s dimulai (planner=%s, %d langkah)",
                 job_id, plan.source, len(plan.steps))
        return self._execute(job_id, plan, start_at=0, results=[])

    def resume(self, job_id: str) -> dict:
        path = self.checkpoint_dir / f"{job_id}.json"
        if not path.exists():
            raise FileNotFoundError(f"Tidak ada checkpoint untuk job {job_id}")
        saved = json.loads(path.read_text(encoding="utf-8"))
        plan = Plan(command=saved["plan"]["command"], source=saved["plan"]["source"],
                    steps=[Step(**s) for s in saved["plan"]["steps"]])
        log.info("Job %s dilanjutkan dari langkah %d", job_id, saved["done"] + 1)
        return self._execute(job_id, plan, start_at=saved["done"],
                             results=saved["results"])

    def _execute(self, job_id: str, plan: Plan, start_at: int,
                 results: list[dict]) -> dict:
        needs_browser = any(s.action in _BROWSER_ACTIONS
                            for s in plan.steps[start_at:])
        status = "completed"
        try:
            if needs_browser:
                with BrowserAgent(self.config,
                                  self.config.reports_dir / "screenshots") as agent:
                    self._run_steps(job_id, plan, start_at, results, agent)
            else:
                self._run_steps(job_id, plan, start_at, results, None)
        except Exception as exc:  # checkpoint stays on disk for `resume`
            status = "failed"
            log.exception("Job %s gagal: %s", job_id, exc)
            results.append({"action": "error", "error": f"{type(exc).__name__}: {exc}"})
            self.memory.event(job_id, "error", str(exc))
        md_path, json_path = write_report(
            self.config.reports_dir, job_id, plan.command, status, results)
        self.memory.finish_job(job_id, status,
                               {"results": results, "report": str(md_path)})
        if status == "completed":
            (self.checkpoint_dir / f"{job_id}.json").unlink(missing_ok=True)
        log.info("Job %s %s — laporan: %s", job_id, status, md_path)
        return {"job_id": job_id, "status": status, "results": results,
                "report_md": str(md_path), "report_json": str(json_path)}

    def _run_steps(self, job_id, plan, start_at, results, agent) -> None:
        for index in range(start_at, len(plan.steps)):
            step = plan.steps[index]
            result = self._run_step_with_retry(job_id, index, step, agent)
            results.append(result)
            self.memory.event(job_id, "step", json.dumps(result)[:1000])
            self._checkpoint(job_id, plan, index + 1, results)

    def _run_step_with_retry(self, job_id, index, step, agent) -> dict:
        last_exc: Exception | None = None
        for attempt in range(self.config.max_retries + 1):
            try:
                log.info("Job %s langkah %d: %s", job_id, index + 1, step.action)
                if agent is None:
                    if step.action == "note":
                        return {"action": "note", "note": step.text}
                    if step.action == "wait_seconds":
                        time.sleep(step.seconds)
                        return {"action": "wait_seconds", "seconds": step.seconds}
                    raise RuntimeError(f"Aksi {step.action} membutuhkan browser")
                return agent.run_step(step, job_id, index + 1)
            except PermissionError:
                raise  # robots/safety refusal: retrying will not change it
            except Exception as exc:
                last_exc = exc
                if attempt < self.config.max_retries:
                    wait = 2 ** attempt
                    log.warning("Langkah gagal (%s); coba lagi dalam %ds", exc, wait)
                    time.sleep(wait)
        assert last_exc is not None
        raise last_exc
