# WebWrangler — Multi-Threaded Web Crawler & Site Analyzer

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Code Style](https://img.shields.io/badge/code%20style-PEP%208-ff69b4)](https://peps.python.org/pep-0008/)
[![Tests](https://img.shields.io/badge/tests-84%20passing-brightgreen)](#running-tests)
[![Dependencies](https://img.shields.io/badge/dependencies-zero%20runtime-important)](#installation)
[![Platform](https://img.shields.io/badge/platform-win%20%7C%20macos%20%7C%20linux-lightgrey)]()

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [File Layout](#file-layout)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage Guide](#usage-guide)
  - [CLI Invocation](#cli-invocation)
  - [Real Crawl Example](#real-crawl-example)
  - [Programmatic API](#programmatic-api)
- [Output Specification](#output-specification)
- [Configuration Reference](#configuration-reference)
- [Test Suite](#test-suite)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

**WebWrangler** is a production-grade, multi-threaded web crawler written entirely in Python standard library. It traverses a website up to a configurable depth, downloads and parses each page, classifies content using object-oriented heuristics, maps every discovered hyperlink into a directed site graph, computes PageRank importance scores, and persists everything to a structured directory on disk.

The crawler enforces safety boundaries at every step: it never leaves the origin domain, respects `robots.txt` directives, deduplicates URLs across threads, and applies HTTP timeouts to avoid hanging on unresponsive servers. A pluggable HTML parser strategy allows it to run with zero dependencies (pure `re`-based) or optionally use `BeautifulSoup` for more robust extraction.

The project was designed with professional software engineering principles: modular architecture, clean separation of concerns, thread-safe shared state, comprehensive logging, and a test suite that covers every module end-to-end without requiring network access.

---

## Key Features

| Feature | Implementation Detail |
|---|---|
| **Multi-threaded crawling** | Configurable worker pool (`thread_count`). Thread-safe `queue.Queue` with sentinel-based shutdown. |
| **Domain isolation** | `Security` layer validates `netloc` against the start URL's origin. Cross-domain links are silently dropped. |
| **Robots.txt compliance** | `urllib.robotparser` fetches and enforces `/robots.txt` before every request. Non-blocking on fetch failure. |
| **Loop prevention** | Thread-safe `set` guarded by `threading.Lock`. Each URL is visited at most once. |
| **HTTP timeout & error handling** | 10-second request timeout. `HTTPError` and `URLError` caught per-page without crashing the worker pool. |
| **Content classification** | `PageFactory` inspects parsed text and image count: "price" keyword → `ProductPage`, >5 images → `GalleryPage`, else → `ArticlePage`. |
| **Price extraction** | `ProductPage` uses regex `(?:price\|cost\|\$)\s*[:\-]?\s*(\d+(?:[.,]\d{2})?)` to find prices in text. |
| **Site graph modelling** | `SiteGraph` builds a `dict[str, list[str]]` adjacency map of every crawled page and its outbound links. |
| **PageRank analytics** | Simplified PageRank with configurable damping factor (default 0.85) and 10 power iterations. Handles dangling nodes (zero outbound links) via score redistribution. Sorted descending output. |
| **Structured file output** | Articles → `articles/*.txt`, Products → `products/*.json` (with price), Galleries → `articles/*.txt` + `images/*.ext` for each image. |
| **Rotating file logging** | `RotatingFileHandler` (10 MB per file, 5 backups) + console output. `logs/system.log`. |
| **Pluggable parser strategy** | `ParseStrategy` ABC with `RegexStrategy` (default, zero-dependency) and `BeautifulSoupStrategy` (optional, more robust). |
| **Zero runtime dependencies** | Core functionality uses only `urllib`, `threading`, `queue`, `re`, `json`, `logging`, `os`, `argparse`, `time`, `abc`. |

---

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│   main.py   │────▶│   Crawler    │────▶│  PageFactory  │
│  (entry)    │     │  (threads)   │     │  (classify)   │
└─────────────┘     └──────┬───────┘     └───────┬───────┘
                           │                     │
                           ▼                     ▼
                    ┌──────────────┐     ┌───────────────┐
                    │   Security   │     │    Parser     │
                    │ (domain,     │     │  (strategy)   │
                    │  robots,     │     │               │
                    │  visited)    │     │ RegexStrategy │
                    └──────────────┘     │ BeautifulSoup │
                                         └───────┬───────┘
                                                 │
                                                 ▼
                                         ┌───────────────┐
                                         │    models     │
                                         │  WebPage      │
                                         │  ArticlePage  │
                                         │  ProductPage  │
                                         │  GalleryPage  │
                                         └───────────────┘

┌──────────────┐     ┌───────────────┐     ┌──────────────┐
│  FileOrg.    │◀────│  Analytics    │◀────│   Crawler    │
│  (persist)   │     │  SiteGraph    │     │  (pages,     │
│              │     │  PageRank     │     │   graph)     │
└──────────────┘     └───────────────┘     └──────────────┘
```

**Data flow:**

1. `main.py` parses CLI args, sets up logging, seeds the `Crawler`.
2. `Crawler.start()` places `(start_url, depth=0)` on a thread-safe `queue.Queue`.
3. Worker threads pop URLs, pass them through `Security.allowed()` (domain + robots + visited check).
4. `Crawler._download()` fetches the HTML via `urllib.request`.
5. `PageFactory.create()` delegates to `Parser` for extraction, then instantiates the matching `WebPage` subclass.
6. The page is appended to a thread-safe list; child links are normalised, validated, and enqueued (depth + 1).
7. After the queue drains, `main.py` passes `crawler.graph` to `calculate_pagerank()`.
8. `FileOrganizer.save_all()` writes each page to its type-specific subdirectory.
9. Final reports (`sitemap.txt`, `pagerank.txt`, `report.txt`) are written to the output root.

---

## File Layout

```
webwrangler/
├── main.py                 # CLI entry point, pipeline orchestration
├── crawler.py              # Security (domain/robots/visited) + Crawler (thread pool)
├── parser.py               # ParseStrategy ABC, RegexStrategy, BeautifulSoupStrategy, Parser facade
├── factory.py              # PageFactory — content-based classification
├── models.py               # WebPage, ArticlePage, ProductPage, GalleryPage
├── analytics.py            # SiteGraph (directed graph) + calculate_pagerank()
├── organizer.py            # FileOrganizer — disk persistence for pages/images/reports
├── logger.py               # SystemLogger singleton — rotating file + console
├── test_examples.py        # 84 tests covering all modules (no network required)
├── README.md
├── CONTRIBUTING.md
├── LICENSE
└── .gitignore
```

---

## Prerequisites

- **Python 3.10 or later** (tested on 3.10–3.13)
- No external runtime packages required
- (Optional) `beautifulsoup4` for the alternative HTML parser strategy

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/webwrangler.git
cd webwrangler
```

### 2. (Recommended) Create a virtual environment

```bash
python -m venv venv
```

Activate it:

| Platform | Command |
|---|---|
| Linux / macOS | `source venv/bin/activate` |
| Windows (CMD) | `venv\Scripts\activate.bat` |
| Windows (PowerShell) | `venv\Scripts\Activate.ps1` |

### 3. (Optional) Install BeautifulSoup for robust HTML parsing

```bash
pip install beautifulsoup4
```

**The crawler works perfectly without this step.** It defaults to the `RegexStrategy` parser, which is fast and dependency-free. Install `beautifulsoup4` only if you encounter sites with malformed HTML that the regex parser cannot handle.

### 4. Verify installation

```bash
python test_examples.py
```

All 84 tests should pass.

---

## Usage Guide

### CLI Invocation

```bash
python main.py <start_url> <max_depth> <max_links_per_page> <thread_count> <output_dir>
```

| Argument | Type | Description | Example |
|---|---|---|---|
| `start_url` | `str` | Fully qualified URL to begin crawling | `https://example.com` |
| `max_depth` | `int` | Maximum link depth (0 = only the start page) | `3` |
| `max_links_per_page` | `int` | Max outbound links to enqueue per page | `10` |
| `thread_count` | `int` | Number of concurrent worker threads | `4` |
| `output_dir` | `str` | Root directory for all saved data | `./archive` |

### Real Crawl Example

```bash
python main.py https://example.com 3 10 4 ./archive
```

**What happens:**

1. The crawler fetches `https://example.com` (depth 0).
2. It extracts up to 10 links from the page and enqueues them at depth 1.
3. 4 worker threads pick up those links concurrently, download them, extract their links, and enqueue at depth 2.
4. The process repeats up to depth 3 (`max_depth = 3` covers depths 0, 1, 2, 3).
5. Each page is classified: if the page text contains the word "price" → `ProductPage`; if it has more than 5 images → `GalleryPage`; otherwise → `ArticlePage`.
6. After crawling finishes, pages are saved to disk (articles as `.txt`, products as `.json`), images are downloaded, and analytical reports are generated.
7. Progress is logged to both the console and `archive/logs/system.log`.

### Programmatic API

You can import and use the crawler's components directly in your own Python scripts:

```python
from crawler import Crawler
from analytics import calculate_pagerank, SiteGraph
from organizer import FileOrganizer
from parser import Parser, RegexStrategy, BeautifulSoupStrategy
from factory import PageFactory
from models import WebPage, ArticlePage, ProductPage, GalleryPage
from logger import setup_logging, get_logger

# Configure logging
setup_logging("./my_crawl")

# Crawl a site
crawler = Crawler(
    start_url="https://example.com",
    max_depth=2,
    max_links_per_page=5,
    thread_count=3,
)
pages = crawler.start()

# Run PageRank
ranked = calculate_pagerank(crawler.graph)

# Build a graph object for further analysis
graph = SiteGraph()
graph.from_dict(crawler.graph)
print(f"Nodes: {graph.nodes()}")
print(f"Edges: {graph.edges()}")

# Persist to disk
organizer = FileOrganizer("./my_crawl")
organizer.save_all(pages)
organizer.write_sitemap(crawler.graph)
organizer.write_pagerank(ranked)

# Classify a single page manually
factory = PageFactory()
page = factory.create(
    "https://example.com/product",
    "<html><body><p>price: 49.99</p></body></html>",
    depth=0,
)
print(type(page).__name__)     # ProductPage
print(page.price)              # 49.99
print(page.page_type)          # product

# Use the parser directly
parser = Parser()
html = "<html><head><title>My Page</title></head><body><p>Hello</p></body></html>"
print(parser.get_title(html))  # "My Page"
print(parser.get_links(html))  # []
```

### Switching to the BeautifulSoup Parser

```python
from parser import Parser, BeautifulSoupStrategy

parser = Parser(strategy=BeautifulSoupStrategy())
title = parser.get_title(html)
```

---

## Output Specification

```
<output_dir>/
├── articles/
│   └── *.txt                        # Article pages + gallery metadata
│       Format:
│         URL: <url>
│         Title: <title>
│         Depth: <depth>
│         [Type: gallery]            # Only for gallery pages
│         [Images: <count>]          # Only for gallery pages
│
│         <page text>
│
├── products/
│   └── *.json                       # Structured product data
│       Schema:
│         {
│           "url": "string",
│           "title": "string",
│           "depth": int,
│           "price": "string | null",
│           "text": "string",
│           "images": ["string"]
│         }
│
├── images/
│   └── <slug>_<index>.<ext>        # Downloaded gallery images
│
├── logs/
│   └── system.log                   # Rotating log (10 MB × 5 backups)
│
├── sitemap.txt                      # JSON: { "url": ["child_url", ...], ... }
├── pagerank.txt                     # <url>  <score>  (sorted descending)
└── report.txt                       # key: value  (flat key-value summary)
```

### report.txt fields

| Field | Description |
|---|---|
| `pages_crawled` | Total successfully crawled pages |
| `articles` | Count of pages classified as `ArticlePage` |
| `products` | Count of pages classified as `ProductPage` |
| `galleries` | Count of pages classified as `GalleryPage` |
| `images` | Total images referenced across all pages |
| `failed_pages` | Pages that threw HTTP/network/parse errors |
| `time_seconds` | Wall-clock runtime in seconds |

---

## Configuration Reference

All behavioural knobs are surfaced as CLI arguments or constructor parameters:

| Parameter | Location | Default | Notes |
|---|---|---|---|
| `max_depth` | `Crawler.__init__()` | — | 0 = start page only |
| `max_links_per_page` | `Crawler.__init__()` | — | Capped per page at extraction time |
| `thread_count` | `Crawler.__init__()` | — | Worker pool size |
| `timeout` | `Crawler.REQUEST_TIMEOUT` | `10` | Seconds for `urllib.request.urlopen` |
| `USER_AGENT` | `crawler.py` module constant | `MiniCrawler/1.0` | Sent in HTTP headers |
| `damping` | `calculate_pagerank()` | `0.85` | Must be in (0, 1) |
| `iterations` | `calculate_pagerank()` | `10` | Power-iteration rounds |
| `output_dir` | `FileOrganizer.__init__()` | `archive` | Root save directory |
| `PRODUCT_KEYWORD` | `PageFactory` | `"price"` | Case-insensitive text match |
| `MIN_GALLERY_IMAGES` | `PageFactory` | `5` | Threshold for gallery classification |
| `strategy` | `Parser.__init__()` | `RegexStrategy()` | Pluggable via `ParseStrategy` ABC |

---

## Test Suite

Run all 84 tests with a single command:

```bash
python test_examples.py
```

### Test coverage breakdown

| Category | Tests | What is verified |
|---|---|---|
| **Parser** | 10 | Title/link/image/text extraction, empty HTML, malformed HTML, script/style removal |
| **Factory** | 5 | Article/Product/Gallery classification, priority rules, empty HTML fallback |
| **Models** | 8 | `WebPage.info()`, `ProductPage` price extraction (cost, $, no-match) |
| **PageRank** | 11 | Convergence, dangling nodes, empty/single-node graphs, invalid damping, external-link filtering |
| **SiteGraph** | 3 | Node/edge enumeration, `from_dict()` serialization |
| **Security** | 7 | Domain restriction, scheme filtering, visit deduplication, `is_visited()` |
| **Organizer** | 16 | File creation, JSON validity, content correctness, slug generation, deduplication |
| **Integration** | 2 | Factory→Organizer pipeline, SiteGraph→PageRank pipeline |

All tests use **synthetic HTML** and never make network requests, making them fast and reliable in CI environments.

---

## Contributing

We welcome contributions! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for our development workflow, coding standards, and pull request process.

---

## License

Distributed under the MIT License. See [LICENSE](LICENSE) for full text.
