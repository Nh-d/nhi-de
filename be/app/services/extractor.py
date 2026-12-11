import asyncio
from dataclasses import dataclass
from pathlib import Path

import httpx
from pypdf import PdfReader
import trafilatura

from app.core.config import get_settings

settings = get_settings()


@dataclass(slots=True)
class ExtractedDocument:
    """Extracted text payload from a PDF file or crawled URL."""

    title: str
    source_uri: str
    source_type: str
    pages: list[tuple[int | None, str]]


def extract_pdf_pages(file_path: Path, title: str | None = None) -> ExtractedDocument:
    """Extract text page-by-page from a PDF using pypdf (pure Python, 3.14t safe)."""
    pages: list[tuple[int | None, str]] = []
    reader = PdfReader(str(file_path))
    for page_idx, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append((page_idx, text))

    return ExtractedDocument(
        title=title or file_path.name,
        source_uri=str(file_path),
        source_type="FILE",
        pages=pages,
    )


async def search_google_serper(query: str, num_results: int = 20) -> list[dict[str, str]]:
    """Query Serper.dev Google Search API for top URLs."""
    if not settings.SERPER_API_KEY:
        return []

    payload = {"q": query, "num": min(num_results, 40)}
    headers = {
        "X-API-KEY": settings.SERPER_API_KEY,
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post("https://google.serper.dev/search", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    results: list[dict[str, str]] = []
    for item in data.get("organic", []):
        link = item.get("link")
        if link:
            results.append({"title": item.get("title", link), "url": link})
    return results


async def _fetch_single_url(
    client: httpx.AsyncClient,
    url: str,
    title: str,
) -> ExtractedDocument | None:
    """Fetch and extract clean main content from a URL with a 5s timeout."""
    try:
        resp = await client.get(url, follow_redirects=True, timeout=5.0)
        resp.raise_for_status()
        extracted = await asyncio.to_thread(
            trafilatura.extract,
            resp.text,
            include_comments=False,
            include_tables=True,
        )
        if not extracted or not extracted.strip():
            return None
        return ExtractedDocument(
            title=title,
            source_uri=url,
            source_type="WEB_SEARCH",
            pages=[(None, extracted)],
        )
    except Exception:
        return None


async def crawl_urls_parallel(items: list[dict[str, str]]) -> list[ExtractedDocument]:
    """Concurrently scrape search result URLs with 5s timeout per link."""
    async with httpx.AsyncClient(
        headers={"User-Agent": "NhiDeResearchBot/1.0"}
    ) as client:
        tasks = [_fetch_single_url(client, item["url"], item["title"]) for item in items]
        results = await asyncio.gather(*tasks)
    return [doc for doc in results if doc is not None]
