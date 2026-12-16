"""Playwright browser control: read and operate public web pages.

Only the validated actions from planner.ALLOWED_ACTIONS can run here.
No logins with stored passwords, no CAPTCHA bypass, no form submission of
personal data — PAUL works within each site's rules.
"""
from __future__ import annotations

import time
from pathlib import Path

from .planner import Step
from .safety import USER_AGENT, robots_allows, validate_url


class BrowserAgent:
    def __init__(self, config, screenshot_dir: Path):
        self.config = config
        self.screenshot_dir = screenshot_dir
        self._playwright = None
        self._browser = None
        self._page = None

    def __enter__(self) -> "BrowserAgent":
        from playwright.sync_api import sync_playwright  # imported lazily

        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=self.config.headless)
        context = self._browser.new_context(user_agent=USER_AGENT)
        context.set_default_timeout(self.config.browser_timeout_ms)
        self._page = context.new_page()
        return self

    def __exit__(self, *exc) -> None:
        for closer in (getattr(self._browser, "close", None),
                       getattr(self._playwright, "stop", None)):
            if closer:
                try:
                    closer()
                except Exception:
                    pass

    @property
    def page(self):
        if self._page is None:
            raise RuntimeError("Browser belum dimulai; gunakan 'with BrowserAgent(...)'")
        return self._page

    def run_step(self, step: Step, job_id: str, index: int) -> dict:
        action = step.action
        if action == "note":
            return {"action": action, "note": step.text}
        if action == "wait_seconds":
            time.sleep(step.seconds)
            return {"action": action, "seconds": step.seconds}
        if action == "goto":
            url = validate_url(step.url, self.config.allow_private_urls)
            if self.config.respect_robots and not robots_allows(url):
                raise PermissionError(
                    f"robots.txt situs melarang akses otomatis ke {url}; "
                    "PAUL menghormati aturan situs dan berhenti.")
            response = self.page.goto(url, wait_until="domcontentloaded")
            return {"action": action, "url": self.page.url,
                    "status": response.status if response else None,
                    "title": self.page.title()}
        if action == "extract_text":
            text = self.page.inner_text("body")
            return {"action": action, "url": self.page.url,
                    "title": self.page.title(),
                    "text": text[:8000],
                    "summary": summarize(text)}
        if action == "extract_links":
            links = self.page.eval_on_selector_all(
                "a[href]",
                "els => els.slice(0, 100).map(a => ({text: a.innerText.trim(), href: a.href}))")
            return {"action": action, "url": self.page.url, "links": links}
        if action == "screenshot":
            self.screenshot_dir.mkdir(parents=True, exist_ok=True)
            path = self.screenshot_dir / f"{job_id}-{index}.png"
            try:
                self.page.screenshot(path=str(path), full_page=True,
                                     timeout=45000, animations="disabled")
                return {"action": action, "screenshot": str(path),
                        "scope": "full_page"}
            except Exception:
                pass
            try:
                # Playwright's screenshot waits for web fonts, which can
                # hang on heavy pages (e.g. Wikipedia). Capturing through
                # CDP directly skips that wait.
                import base64
                session = self.page.context.new_cdp_session(self.page)
                shot = session.send("Page.captureScreenshot",
                                    {"format": "png",
                                     "captureBeyondViewport": False})
                path.write_bytes(base64.b64decode(shot["data"]))
                return {"action": action, "screenshot": str(path),
                        "scope": "viewport"}
            except Exception as exc:
                # A failed screenshot must not fail the whole job; the
                # report records it as a kendala instead.
                return {"action": action, "screenshot": None,
                        "kendala": f"Screenshot gagal: {exc}"}
        if action == "click_text":
            self.page.get_by_text(step.text, exact=False).first.click()
            self.page.wait_for_load_state("domcontentloaded")
            return {"action": action, "clicked": step.text,
                    "url": self.page.url, "title": self.page.title()}
        if action == "assert_text_contains":
            body = self.page.inner_text("body")
            found = step.text.lower() in body.lower()
            if not found:
                raise AssertionError(f"Teks tidak ditemukan di halaman: {step.text!r}")
            return {"action": action, "found": True, "text": step.text}
        raise ValueError(f"Aksi tidak dikenal: {action!r}")


def summarize(text: str, max_sentences: int = 5) -> str:
    """Small extractive summary (works offline, no API key needed)."""
    lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) > 40]
    seen, picked = set(), []
    for line in lines:
        key = line[:80].lower()
        if key not in seen:
            seen.add(key)
            picked.append(line)
        if len(picked) >= max_sentences:
            break
    return " ".join(picked)[:1500]
