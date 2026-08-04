"""Render a web page and export the text of all ``.text_layer`` elements."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup


OUTPUT_FILE = Path("output.md")


def get_url(url_argument: str | None) -> str:
    """Return a valid URL, asking interactively when no CLI URL was supplied."""
    url = url_argument or input("Website-URL eingeben: ").strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Bitte eine vollständige http://- oder https://-URL eingeben.")
    return url


def render_html(url: str, timeout_ms: int) -> str:
    """Render *url* headlessly with JavaScript enabled and return its final HTML."""
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError(
            "Playwright fehlt. Installiere zuerst 'pip install -r requirements.txt' "
            "und danach 'playwright install chromium'."
        ) from error

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            try:
                page.wait_for_load_state("networkidle", timeout=timeout_ms)
            except PlaywrightTimeoutError:
                # Some sites continuously poll; DOMContentLoaded still gives us a usable page.
                pass
            return page.content()
        finally:
            browser.close()


def extract_text_layers(html: str) -> list[str]:
    """Find elements whose class contains ``text_layer`` and extract their text."""
    soup = BeautifulSoup(html, "html.parser")
    layers = soup.find_all(class_="text_layer")
    return [layer.get_text(" ", strip=True) for layer in layers if layer.get_text(strip=True)]


def write_markdown(url: str, texts: list[str], output_file: Path = OUTPUT_FILE) -> None:
    """Persist the extracted outer text in a simple, readable Markdown document."""
    lines = ["# Extrahierte text_layer-Inhalte", "", f"Quelle: {url}", ""]
    if texts:
        for number, text in enumerate(texts, start=1):
            lines.extend([f"## Element {number}", "", text, ""])
    else:
        lines.extend(["Keine Elemente mit der Klasse `text_layer` gefunden.", ""])
    output_file.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Rendert eine Website mit JavaScript und extrahiert .text_layer-Inhalte."
    )
    parser.add_argument("url", nargs="?", help="Website-URL; ohne Angabe wird sie abgefragt.")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout in Sekunden (Standard: 30).")
    args = parser.parse_args()

    try:
        url = get_url(args.url)
        html = render_html(url, args.timeout * 1000)
        texts = extract_text_layers(html)
        write_markdown(url, texts)
    except (ValueError, EOFError) as error:
        print(f"Eingabefehler: {error}", file=sys.stderr)
        return 2
    except Exception as error:
        print(f"Fehler beim Rendern oder Extrahieren: {error}", file=sys.stderr)
        return 1

    if texts:
        print("Extrahierte Inhalte:")
        for number, text in enumerate(texts, start=1):
            print(f"[{number}] {text}")
    else:
        print("Keine Elemente mit der Klasse 'text_layer' gefunden.")
    print(f"Markdown-Datei geschrieben: {OUTPUT_FILE.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
