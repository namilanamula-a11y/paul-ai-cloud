"""Human-readable reports (Markdown + JSON) for every job."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def write_report(reports_dir: Path, job_id: str, command: str,
                 status: str, results: list[dict]) -> tuple[Path, Path]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    errors = [r["error"] for r in results if r.get("action") == "error"]
    lines = [f"# Laporan PAUL AI — {job_id}", "",
             f"- Waktu: {stamp}", f"- Perintah: {command}",
             f"- Status: **{status}**",
             f"- Kendala: {'; '.join(errors) if errors else 'Tidak ada kendala.'}",
             ""]
    for i, result in enumerate(results, 1):
        lines.append(f"## Langkah {i}: {result.get('action', '?')}")
        for key, value in result.items():
            if key == "action":
                continue
            text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
            lines.append(f"- **{key}**: {text[:2000]}")
        lines.append("")
    md_path = reports_dir / f"{job_id}.md"
    json_path = reports_dir / f"{job_id}.json"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    json_path.write_text(json.dumps(
        {"job_id": job_id, "command": command, "status": status,
         "kendala": errors, "results": results},
        ensure_ascii=False, indent=2), encoding="utf-8")
    return md_path, json_path
