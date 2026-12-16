"""Turn a natural-language command into a validated plan of steps.

Two modes:
1. AI mode — if AI_API_KEY is set, any OpenAI-compatible provider plans the
   job. The model's output is validated against a strict action schema;
   anything outside it is rejected.
2. Built-in mode — no key needed (free). A rule-based planner understands
   common Indonesian/English commands, so PAUL works out of the box.
"""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import asdict, dataclass, field

ALLOWED_ACTIONS = {
    "goto", "extract_text", "extract_links", "screenshot",
    "click_text", "wait_seconds", "assert_text_contains", "note",
}

_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)


@dataclass
class Step:
    action: str
    url: str = ""
    text: str = ""
    seconds: float = 0.0

    def validate(self) -> "Step":
        if self.action not in ALLOWED_ACTIONS:
            raise ValueError(f"Aksi tidak diizinkan: {self.action!r}")
        if self.action == "goto" and not self.url:
            raise ValueError("Langkah 'goto' membutuhkan url")
        if self.action in {"click_text", "assert_text_contains", "note"} and not self.text:
            raise ValueError(f"Langkah {self.action!r} membutuhkan text")
        if self.action == "wait_seconds":
            self.seconds = max(0.0, min(float(self.seconds), 30.0))
        return self


MODES = ("auto", "ringkas", "tautan", "screenshot", "lengkap")


@dataclass
class Plan:
    command: str
    steps: list[Step] = field(default_factory=list)
    source: str = "builtin"  # "builtin" | "ai"
    url: str = ""
    mode: str = "auto"

    def to_dict(self) -> dict:
        return {"command": self.command, "source": self.source,
                "url": self.url, "mode": self.mode,
                "steps": [asdict(s) for s in self.steps]}


def extract_url(command: str) -> str:
    match = _URL_RE.search(command)
    return match.group(0).rstrip(").,") if match else ""


def builtin_plan(command: str, url: str = "", mode: str = "auto") -> Plan:
    """Dynamic input: free-text instruction + optional explicit URL + mode.

    The explicit URL (GitHub Actions `url` input) wins over any URL written
    inside the instruction, so users can type a plain instruction and paste
    the target site separately from their phone.
    """
    if mode not in MODES:
        raise ValueError(f"Mode tidak dikenal: {mode!r} (pilih: {', '.join(MODES)})")
    text = command.lower()
    url = (url or "").strip() or extract_url(command)
    steps: list[Step] = []
    if url:
        steps.append(Step("goto", url=url))
        click = re.search(r"(?:klik|click)\s+[\"']([^\"']+)[\"']", command, re.IGNORECASE)
        if mode == "ringkas":
            steps.append(Step("extract_text"))
        elif mode == "tautan":
            steps.append(Step("extract_links"))
        elif mode == "screenshot":
            steps.append(Step("screenshot"))
            steps.append(Step("extract_text"))
        elif mode == "lengkap":
            steps.append(Step("extract_links"))
            steps.append(Step("screenshot"))
            steps.append(Step("extract_text"))
        else:  # auto: infer intent from the instruction wording
            if any(k in text for k in ("tautan", "link")):
                steps.append(Step("extract_links"))
            if any(k in text for k in ("screenshot", "tangkapan layar", "foto layar")):
                steps.append(Step("screenshot"))
            if click:
                steps.append(Step("click_text", text=click.group(1)))
            if any(k in text for k in ("baca", "ringkas", "rangkum", "isi", "judul",
                                       "read", "summar", "extract", "cek", "check")) \
                    or len(steps) == 1:
                steps.append(Step("extract_text"))
        if click and mode != "auto":
            steps.insert(1, Step("click_text", text=click.group(1)))
    else:
        steps.append(Step("note", text=f"Perintah diterima: {command}"))
        steps.append(Step("note", text="Tidak ada URL pada perintah/input; "
                                       "isi kolom URL agar PAUL membuka halaman web."))
    return Plan(command=command, steps=[s.validate() for s in steps],
                source="builtin", url=url, mode=mode)


_AI_SYSTEM = (
    "You are PAUL, a careful web agent planner. Convert the user command into "
    "JSON only: {\"steps\":[{\"action\":...,\"url\":...,\"text\":...,\"seconds\":...}]}. "
    f"Allowed actions: {sorted(ALLOWED_ACTIONS)}. Start with goto when a URL is "
    "involved. Never plan logins, purchases, form submissions with personal "
    "data, or anything that violates a website's terms."
)


def ai_plan(command: str, api_key: str, base_url: str, model: str,
            timeout: int = 60, url: str = "", mode: str = "auto") -> Plan:
    context = command
    if url:
        context += f"\nTarget URL (use this exact URL): {url}"
    if mode != "auto":
        context += f"\nRequested mode: {mode} (ringkas=summarize text, " \
                   "tautan=extract links, screenshot=screenshot+text, " \
                   "lengkap=links+screenshot+text)"
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": _AI_SYSTEM},
                     {"role": "user", "content": context}],
        "response_format": {"type": "json_object"},
        "temperature": 0,
    }).encode()
    request = urllib.request.Request(
        f"{base_url}/chat/completions", data=payload, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode())
    content = body["choices"][0]["message"]["content"]
    raw_steps = json.loads(content)["steps"]
    steps = [Step(action=str(s.get("action", "")), url=str(s.get("url", "")),
                  text=str(s.get("text", "")),
                  seconds=float(s.get("seconds", 0) or 0)).validate()
             for s in raw_steps]
    if not steps:
        raise ValueError("AI mengembalikan rencana kosong")
    return Plan(command=command, steps=steps, source="ai", url=url, mode=mode)


def make_plan(command: str, config, url: str = "", mode: str = "auto") -> Plan:
    """AI when a key is configured; graceful fallback to the built-in planner."""
    if config.ai_api_key:
        try:
            return ai_plan(command, config.ai_api_key, config.ai_base_url,
                           config.ai_model, url=url, mode=mode)
        except Exception:
            pass  # never let a provider outage stop the job entirely
    return builtin_plan(command, url=url, mode=mode)
