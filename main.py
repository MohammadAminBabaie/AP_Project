"""CLI entry point for the multi-threaded web crawler.

Usage::

    python main.py <start_url> <max_depth> <max_links> <threads> <output_dir>

Example::

    python main.py https://example.com 3 10 5 ./archive
"""

import time
import argparse
import sys
from typing import Dict, Any

from crawler import Crawler
from analytics import calculate_pagerank
from organizer import FileOrganizer
from logger import setup_logging, get_logger

log = get_logger("main")


def _parse_arguments() -> argparse.Namespace:
    """Parse and validate CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Multi-threaded web crawler with content classification"
    )
    parser.add_argument("start_url", help="URL to start crawling from")
    parser.add_argument("max_depth", type=int, help="Maximum link depth to follow")
    parser.add_argument(
        "max_links_per_page", type=int, help="Maximum links to follow per page"
    )
    parser.add_argument("thread_count", type=int, help="Number of worker threads")
    parser.add_argument("output_dir", help="Root folder for saved data")
    return parser.parse_args()


def _build_report_stats(
    pages: list, crawler: Crawler, elapsed: float
) -> Dict[str, Any]:
    """Aggregate crawl statistics for the final report."""
    articles: int = sum(1 for p in pages if p.page_type == "article")
    products: int = sum(1 for p in pages if p.page_type == "product")
    galleries: int = sum(1 for p in pages if p.page_type == "gallery")
    total_images: int = sum(len(p.images) for p in pages)

    return {
        "pages_crawled": len(pages),
        "articles": articles,
        "products": products,
        "galleries": galleries,
        "images": total_images,
        "failed_pages": crawler.failed,
        "time_seconds": elapsed,
    }


def main() -> None:
    """Orchestrate the crawl, analysis, and persistence pipeline."""
    args = _parse_arguments()

    setup_logging(args.output_dir)
    log = get_logger("main")

    if not args.start_url.strip().startswith(("http://", "https://")):
        log.error("start_url must begin with http:// or https://")
        sys.exit(1)

    log.info(f"Output directory: {args.output_dir}")

    start_time: float = time.time()

    crawler = Crawler(
        args.start_url,
        args.max_depth,
        args.max_links_per_page,
        args.thread_count,
    )
    pages = crawler.start()

    ranked = calculate_pagerank(crawler.graph)

    organizer = FileOrganizer(args.output_dir)
    organizer.save_all(pages)
    organizer.write_sitemap(crawler.graph)
    organizer.write_pagerank(ranked)

    elapsed: float = round(time.time() - start_time, 2)
    stats = _build_report_stats(pages, crawler, elapsed)
    organizer.write_report(stats)

    log.info(f"Done in {elapsed:.2f}s - {len(pages)} pages, {crawler.failed} failed")
    print(f"Done. Results in {args.output_dir}")


if __name__ == "__main__":
    main()
