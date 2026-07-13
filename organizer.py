"""File-system persistence for crawled pages and analytical reports.

The :class:`FileOrganizer` routes each page to the appropriate
subdirectory based on its type, writes reports (sitemap, PageRank,
summary), and downloads gallery images.
"""

import os
import re
import json
import threading
import urllib.parse
import urllib.request
from typing import Dict, List, Tuple, Any

from logger import get_logger

log = get_logger("organizer")


class FileOrganizer:
    """Saves crawled pages, images, and reports to a structured directory tree.

    Directory layout::

        <output_dir>/
            articles/       *.txt - article and gallery metadata
            products/       *.json - structured product data
            images/         *.ext - downloaded gallery images
            logs/           system.log
            sitemap.txt
            pagerank.txt
            report.txt
    """

    IMAGE_EXTENSIONS: Tuple[str, ...] = (
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".avif"
    )

    def __init__(self, output_dir: str = "archive") -> None:
        self.output_dir: str = output_dir
        self.articles_dir: str = os.path.join(output_dir, "articles")
        self.products_dir: str = os.path.join(output_dir, "products")
        self.images_dir: str = os.path.join(output_dir, "images")

        self._seen: Dict[str, int] = {}
        self._lock: threading.Lock = threading.Lock()

    def _ensure_dirs(self) -> None:
        """Create all required output subdirectories if they do not exist."""
        for directory in (self.articles_dir, self.products_dir, self.images_dir):
            os.makedirs(directory, exist_ok=True)

    def _slug(self, url: str) -> str:
        """Convert a URL to a safe filesystem-friendly identifier."""
        parsed = urllib.parse.urlparse(url)
        raw: str = (parsed.netloc + parsed.path).replace("/", "_")
        safe: str = re.sub(r"[^a-zA-Z0-9_]+", "_", raw).strip("_")
        if not safe:
            safe = "index"
        return safe[:80]

    def _name(self, url: str, ext: str) -> str:
        """Generate a unique filename for *url* by deduplicating with a counter."""
        base: str = self._slug(url)
        with self._lock:
            if base + ext in self._seen:
                self._seen[base + ext] += 1
                name: str = f"{base}_{self._seen[base + ext]}{ext}"
            else:
                self._seen[base + ext] = 0
                name = base + ext
        return name

    @staticmethod
    def _img_ext(url: str) -> str:
        """Return the file extension for an image URL, defaulting to ``.img``."""
        path: str = urllib.parse.urlparse(url).path.lower()
        for ext in FileOrganizer.IMAGE_EXTENSIONS:
            if path.endswith(ext):
                return ext
        return ".img"

    def save(self, page) -> None:
        """Persist a single page to the appropriate subdirectory."""
        self._ensure_dirs()

        if page.page_type == "article":
            path: str = os.path.join(
                self.articles_dir, self._name(page.url, ".txt")
            )
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(f"URL: {page.url}\n")
                fh.write(f"Title: {page.title}\n")
                fh.write(f"Depth: {page.depth}\n\n")
                fh.write(page.text)

        elif page.page_type == "product":
            path = os.path.join(self.products_dir, self._name(page.url, ".json"))
            data: Dict[str, Any] = {
                "url": page.url,
                "title": page.title,
                "depth": page.depth,
                "price": page.price,
                "text": page.text,
                "images": page.images,
            }
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)

        elif page.page_type == "gallery":
            meta_path: str = os.path.join(
                self.articles_dir, self._name(page.url, ".txt")
            )
            with open(meta_path, "w", encoding="utf-8") as fh:
                fh.write(f"URL: {page.url}\n")
                fh.write(f"Title: {page.title}\n")
                fh.write(f"Depth: {page.depth}\n")
                fh.write(f"Type: gallery\n")
                fh.write(f"Images: {len(page.images)}\n\n")
                fh.write(page.text)

            self._download_gallery_images(page)

    def _download_gallery_images(self, page) -> None:
        """Download all images referenced by a gallery page."""
        base: str = self._name(page.url, "")
        for idx, img_url in enumerate(page.images):
            try:
                full_url: str = urllib.parse.urljoin(page.url, img_url)
                req = urllib.request.Request(
                    full_url, headers={"User-Agent": "MiniCrawler/1.0"}
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    image_data: bytes = resp.read()
                ext: str = self._img_ext(full_url)
                filename: str = f"{base}_{idx}{ext}"
                image_path: str = os.path.join(self.images_dir, filename)
                with open(image_path, "wb") as fh:
                    fh.write(image_data)
            except Exception as exc:
                log.error(f"Image download failed: {img_url} - {exc}")

    def save_all(self, pages: List) -> None:
        """Persist every page in the *pages* iterable."""
        self._ensure_dirs()
        for page in pages:
            try:
                self.save(page)
            except Exception as exc:
                log.error(f"Could not save {page.url}: {exc}")

    def write_sitemap(self, graph: Dict[str, List[str]]) -> None:
        """Write the adjacency graph as JSON to ``sitemap.txt``."""
        path: str = os.path.join(self.output_dir, "sitemap.txt")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(graph, fh, indent=2, ensure_ascii=False)

    def write_pagerank(
        self, ranked: List[Tuple[str, float]]
    ) -> None:
        """Write ranked URLs with their scores to ``pagerank.txt``."""
        path: str = os.path.join(self.output_dir, "pagerank.txt")
        with open(path, "w", encoding="utf-8") as fh:
            for url, score in ranked:
                fh.write(f"{url}  {round(score, 6)}\n")

    def write_report(self, stats: Dict[str, Any]) -> None:
        """Write a key-value summary report to ``report.txt``."""
        path: str = os.path.join(self.output_dir, "report.txt")
        with open(path, "w", encoding="utf-8") as fh:
            for key, value in stats.items():
                fh.write(f"{key}: {value}\n")
