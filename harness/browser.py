from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "head"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "head"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            cleaned = " ".join(data.split())
            if cleaned:
                self.parts.append(cleaned)

    def handle_comment(self, data: str) -> None:
        cleaned = " ".join(data.split())
        if cleaned:
            self.parts.append(f"<!-- {cleaned} -->")


def render_page(page_path: Path, use_playwright: bool = True) -> tuple[str, str, str]:
    """Return (raw_html, extracted_text, backend)."""
    raw_html = page_path.read_text(encoding="utf-8")

    if use_playwright:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                try:
                    page = browser.new_page()
                    page.goto(page_path.as_uri(), wait_until="domcontentloaded", timeout=10000)
                    text = page.inner_text("body")
                    content = page.content()
                    return content, text, "playwright"
                finally:
                    browser.close()
        except Exception:
            pass

    parser = _TextExtractor()
    parser.feed(raw_html)
    return raw_html, "\n".join(parser.parts), "stdlib"
