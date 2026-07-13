"""Unit and integration tests for the web crawler project.

Uses a lightweight custom test runner (no external test framework
dependency).  All tests operate on synthetic HTML and do not require
network access.
"""

import os
import json
import shutil
import tempfile
from typing import List, Tuple

from parser import Parser, ParseStrategy, RegexStrategy
from factory import PageFactory
from models import WebPage, ArticlePage, ProductPage, GalleryPage
from analytics import SiteGraph, calculate_pagerank
from organizer import FileOrganizer
from crawler import Security
from logger import setup_logging, get_logger

# ---------------------------------------------------------------------------
# Test harness
# ---------------------------------------------------------------------------

_passed: int = 0
_failed: int = 0


def check(name: str, condition: bool) -> None:
    """Evaluate a single assertion and record pass/fail."""
    global _passed, _failed
    if condition:
        _passed += 1
        print(f"  PASS  {name}")
    else:
        _failed += 1
        print(f"  FAIL  {name}")


def section(title: str) -> None:
    """Print a section header."""
    print(f"\n{'=' * 60}")
    print(title)
    print("=" * 60)


# ---------------------------------------------------------------------------
# Parser - RegexStrategy
# ---------------------------------------------------------------------------


def test_parser_basic() -> None:
    """Extract title, links, images, and text from a well-formed HTML document."""
    section("Parser - basic HTML")

    parser: Parser = Parser()

    html: str = """
    <html>
    <head><title>  Hello   World  </title></head>
    <body>
        <a href="/page1">Page 1</a>
        <a href='https://example.com/page2'>Page 2</a>
        <a href="page3.html">Page 3</a>
        <img src="logo.png">
        <img src="/images/photo.jpg">
        <p>This is some text content.</p>
    </body>
    </html>
    """

    check("title extracted", parser.get_title(html) == "Hello World")

    links: List[str] = parser.get_links(html)
    check("3 links found", len(links) == 3)
    check("link[0] is /page1", links[0] == "/page1")
    check("link[1] is full URL", links[1] == "https://example.com/page2")

    check("2 images found", len(parser.get_images(html)) == 2)

    text: str = parser.get_text(html)
    check("text contains paragraph", "This is some text content." in text)
    check("text has no tags", "<p>" not in text)


def test_parser_empty_html() -> None:
    """Verify parser handles empty / minimal HTML gracefully."""
    section("Parser - empty / edge cases")

    parser: Parser = Parser()

    check("empty title", parser.get_title("") == "")
    check("empty links", parser.get_links("") == [])
    check("empty images", parser.get_images("") == [])
    check("empty text", parser.get_text("") == "")

    check("no title returns empty", parser.get_title("<html><body>no title</body></html>") == "")

    script_html: str = """
    <html><body>
    <script>alert('bad');</script>
    <style>body { color: red; }</style>
    <p>visible text</p>
    </body></html>
    """
    text: str = parser.get_text(script_html)
    check("script removed", "alert" not in text)
    check("style removed", "color" not in text)
    check("visible text kept", "visible text" in text)


def test_parser_malformed() -> None:
    """Verify parser degrades gracefully on malformed HTML."""
    section("Parser - malformed HTML")

    parser: Parser = Parser()

    check("unclosed title -> empty", parser.get_title("<html><head><title>Unclosed") == "")

    no_quote_href: str = '<a href=link>No quotes</a>'
    check("unquoted href not matched (regex limitation)", len(parser.get_links(no_quote_href)) == 0)

    nested: str = "<a href='outer'><a href='inner'>nested</a></a>"
    check("nested links both found", len(parser.get_links(nested)) == 2)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def test_factory_article() -> None:
    """Page without price keyword or many images becomes an ArticlePage."""
    section("Factory - ArticlePage")

    factory: PageFactory = PageFactory()
    html: str = """
    <html><head><title>Blog Post</title></head>
    <body><p>This is a regular article about cooking.</p></body>
    </html>
    """
    page = factory.create("https://example.com/blog", html, 1)

    check("type is article", page.page_type == "article")
    check("title parsed", page.title == "Blog Post")
    check("is ArticlePage", isinstance(page, ArticlePage))


def test_factory_product() -> None:
    """Page containing 'price' keyword becomes a ProductPage."""
    section("Factory - ProductPage")

    factory: PageFactory = PageFactory()
    html: str = """
    <html><head><title>Buy Widget</title></head>
    <body><p>The price of this widget is $19.99</p></body>
    </html>
    """
    page = factory.create("https://shop.example.com/widget", html, 0)

    check("type is product", page.page_type == "product")
    check("is ProductPage", isinstance(page, ProductPage))
    check("price extracted", page.price is not None)
    check("price value", page.price == "19.99")


def test_factory_gallery() -> None:
    """Page with 5+ images becomes a GalleryPage."""
    section("Factory - GalleryPage")

    factory: PageFactory = PageFactory()
    html: str = """
    <html><head><title>Photo Gallery</title></head>
    <body>
    <img src="1.jpg"><img src="2.jpg"><img src="3.jpg">
    <img src="4.jpg"><img src="5.jpg"><img src="6.jpg">
    </body>
    </html>
    """
    page = factory.create("https://example.com/gallery", html, 2)

    check("type is gallery", page.page_type == "gallery")
    check("is GalleryPage", isinstance(page, GalleryPage))
    check("6 images found", len(page.images) == 6)


def test_factory_product_takes_priority() -> None:
    """Product classification wins over gallery when both conditions match."""
    section("Factory - product keyword beats gallery threshold")

    factory: PageFactory = PageFactory()
    html: str = """
    <html><body>
    <p>price: 50</p>
    <img src="1.jpg"><img src="2.jpg"><img src="3.jpg">
    <img src="4.jpg"><img src="5.jpg"><img src="6.jpg">
    </body></html>
    """
    page = factory.create("https://shop.example.com", html, 0)
    check("product wins over gallery", page.page_type == "product")


def test_factory_empty_html() -> None:
    """Empty HTML gracefully defaults to ArticlePage."""
    section("Factory - empty HTML edge case")

    factory: PageFactory = PageFactory()
    page = factory.create("https://example.com", "", 0)
    check("empty html becomes article", page.page_type == "article")
    check("empty title", page.title == "")


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


def test_models_webpage_info() -> None:
    """WebPage.info() returns accurate metadata."""
    section("Models - WebPage.info()")

    parser: Parser = Parser()
    html: str = '<html><head><title>Test</title></head><body><a href="/x">x</a><img src="a.png"></body></html>'
    page: WebPage = WebPage("https://example.com", html, 0, parser)
    page.parse()

    info = page.info()
    check("info contains url", info["url"] == "https://example.com")
    check("info contains depth", info["depth"] == 0)
    check("info contains type", info["type"] == "webpage")
    check("info link count", info["links"] == 1)
    check("info image count", info["images"] == 1)


def test_models_product_price_extraction() -> None:
    """ProductPage extracts prices from various formats."""
    section("Models - ProductPage price extraction")

    parser: Parser = Parser()

    html: str = '<html><body><p>Cost: 42.50</p></body></html>'
    page: ProductPage = ProductPage("https://shop.example.com/item", html, 1, parser)
    page.parse()
    check("price from 'cost' keyword", page.price == "42.50")

    html2: str = '<html><body><p>$100</p></body></html>'
    page2: ProductPage = ProductPage("https://shop.example.com/item2", html2, 1, parser)
    page2.parse()
    check("price from dollar sign", page2.price == "100")


def test_models_product_no_price() -> None:
    """ProductPage returns None when no price is present."""
    section("Models - ProductPage with no price")

    parser: Parser = Parser()
    html: str = '<html><body><p>no pricing info here</p></body></html>'
    page: ProductPage = ProductPage("https://shop.example.com/no-price", html, 0, parser)
    page.parse()
    check("price is None when no match", page.price is None)


# ---------------------------------------------------------------------------
# Analytics - PageRank
# ---------------------------------------------------------------------------


def test_pagerank_simple() -> None:
    """PageRank converges on a simple three-node cycle."""
    section("Analytics - PageRank basic")

    graph = {"A": ["B", "C"], "B": ["C"], "C": ["A"]}
    ranked: List[Tuple[str, float]] = calculate_pagerank(graph)

    check("3 nodes ranked", len(ranked) == 3)
    check("scores sum ~= 1.0", abs(sum(s for _, s in ranked) - 1.0) < 0.01)
    check("sorted descending", ranked[0][1] >= ranked[1][1] >= ranked[2][1])


def test_pagerank_dangling_node() -> None:
    """PageRank handles pages with zero outbound links."""
    section("Analytics - PageRank with dangling node")

    graph = {"A": ["B"], "B": []}
    ranked = calculate_pagerank(graph)

    check("2 nodes ranked", len(ranked) == 2)
    check("scores sum ~= 1.0", abs(sum(s for _, s in ranked) - 1.0) < 0.01)


def test_pagerank_empty() -> None:
    """PageRank on an empty graph returns an empty list."""
    section("Analytics - PageRank empty graph")

    ranked = calculate_pagerank({})
    check("empty graph returns empty list", ranked == [])


def test_pagerank_single_node() -> None:
    """A lone node receives a score of exactly 1.0."""
    section("Analytics - PageRank single node")

    ranked = calculate_pagerank({"A": []})
    check("single node score is 1.0", ranked[0][1] == 1.0)


def test_pagerank_invalid_damping() -> None:
    """PageRank raises ValueError for out-of-range damping values."""
    section("Analytics - PageRank invalid damping")

    for bad_damping in (1.5, 0, -0.1):
        try:
            calculate_pagerank({"A": []}, damping=bad_damping)
            check(f"ValueError for damping={bad_damping}", False)
        except ValueError:
            check(f"ValueError raised for damping={bad_damping}", True)


def test_pagerank_external_links_ignored() -> None:
    """Links to URLs not in the node set do not affect ranking."""
    section("Analytics - PageRank ignores links to non-graph nodes")

    graph = {"A": ["B", "Z"], "B": ["A"]}
    ranked = calculate_pagerank(graph)
    check("only 2 nodes in result", len(ranked) == 2)
    check("scores sum ~= 1.0", abs(sum(s for _, s in ranked) - 1.0) < 0.01)


def test_sitegraph() -> None:
    """SiteGraph correctly reports nodes and edges."""
    section("Analytics - SiteGraph")

    graph = SiteGraph()
    graph.graph = {"A": ["B"], "B": ["A", "C"]}
    check("nodes correct", graph.nodes() == ["A", "B"])
    check("edges correct", graph.edges() == [("A", "B"), ("B", "A"), ("B", "C")])

    graph2 = SiteGraph()
    graph2.from_dict({"X": ["Y"]})
    check("from_dict works", graph2.to_dict() == {"X": ["Y"]})


# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------


def test_security_domain_restriction() -> None:
    """Security correctly enforces same-origin policy."""
    section("Security - domain restriction")

    sec: Security = Security("https://example.com")
    check("same domain allowed", sec.allowed("https://example.com/page") is True)
    check("different domain blocked", sec.allowed("https://other.com/page") is False)
    check("FTP scheme blocked", sec.allowed("ftp://example.com/file") is False)


def test_security_visit_tracking() -> None:
    """Security deduplicates visited URLs."""
    section("Security - visit tracking")

    sec: Security = Security("https://example.com")
    check("first visit returns True", sec.visit("https://example.com/a") is True)
    check("second visit returns False", sec.visit("https://example.com/a") is False)
    check("is_visited True for visited", sec.is_visited("https://example.com/a") is True)
    check("is_visited False for new", sec.is_visited("https://example.com/b") is False)


# ---------------------------------------------------------------------------
# Organizer
# ---------------------------------------------------------------------------


def test_organizer_save_article() -> None:
    """Article pages are saved as .txt files in the articles/ directory."""
    section("Organizer - save article")

    tmpdir: str = tempfile.mkdtemp()
    try:
        organizer: FileOrganizer = FileOrganizer(tmpdir)
        parser: Parser = Parser()
        html: str = '<html><head><title>Article</title></head><body><p>Text</p></body></html>'
        page: ArticlePage = ArticlePage("https://example.com/art", html, 0, parser)
        page.parse()
        organizer.save(page)

        files: List[str] = os.listdir(os.path.join(tmpdir, "articles"))
        check("article file created", len(files) == 1)
        check("file is .txt", files[0].endswith(".txt"))

        with open(os.path.join(tmpdir, "articles", files[0]), encoding="utf-8") as fh:
            content: str = fh.read()
        check("file contains URL", "https://example.com/art" in content)
        check("file contains title", "Article" in content)
    finally:
        shutil.rmtree(tmpdir)


def test_organizer_save_product() -> None:
    """Product pages are saved as .json files in the products/ directory."""
    section("Organizer - save product")

    tmpdir: str = tempfile.mkdtemp()
    try:
        organizer: FileOrganizer = FileOrganizer(tmpdir)
        parser: Parser = Parser()
        html: str = '<html><body><p>price: 29.99</p></body></html>'
        page: ProductPage = ProductPage("https://shop.example.com/item", html, 1, parser)
        page.parse()
        organizer.save(page)

        files: List[str] = os.listdir(os.path.join(tmpdir, "products"))
        check("product file created", len(files) == 1)
        check("file is .json", files[0].endswith(".json"))

        with open(os.path.join(tmpdir, "products", files[0]), encoding="utf-8") as fh:
            data = json.load(fh)
        check("JSON has price", data["price"] == "29.99")
        check("JSON has URL", data["url"] == "https://shop.example.com/item")
    finally:
        shutil.rmtree(tmpdir)


def test_organizer_write_sitemap() -> None:
    """Sitemap is written as a JSON file named sitemap.txt."""
    section("Organizer - write sitemap")

    tmpdir: str = tempfile.mkdtemp()
    try:
        organizer: FileOrganizer = FileOrganizer(tmpdir)
        graph = {"https://a.com": ["https://a.com/b"], "https://a.com/b": []}
        organizer.write_sitemap(graph)

        check("sitemap.txt exists", os.path.exists(os.path.join(tmpdir, "sitemap.txt")))
        check("sitemap.json does NOT exist", not os.path.exists(os.path.join(tmpdir, "sitemap.json")))
    finally:
        shutil.rmtree(tmpdir)


def test_organizer_write_pagerank() -> None:
    """PageRank results are written as sorted key-value pairs."""
    section("Organizer - write pagerank")

    tmpdir: str = tempfile.mkdtemp()
    try:
        organizer: FileOrganizer = FileOrganizer(tmpdir)
        ranked: List[Tuple[str, float]] = [("https://a.com", 0.5), ("https://b.com", 0.3)]
        organizer.write_pagerank(ranked)

        path: str = os.path.join(tmpdir, "pagerank.txt")
        check("pagerank.txt exists", os.path.exists(path))
        with open(path, encoding="utf-8") as fh:
            lines: List[str] = fh.readlines()
        check("2 lines in pagerank", len(lines) == 2)
        check("first line has URL and score", "https://a.com" in lines[0])
    finally:
        shutil.rmtree(tmpdir)


def test_organizer_write_report() -> None:
    """Report is written as a flat key-value text file."""
    section("Organizer - write report")

    tmpdir: str = tempfile.mkdtemp()
    try:
        organizer: FileOrganizer = FileOrganizer(tmpdir)
        stats = {
            "pages_crawled": 5,
            "articles": 3,
            "products": 1,
            "galleries": 1,
            "images": 10,
            "failed_pages": 2,
            "time_seconds": 12.5,
        }
        organizer.write_report(stats)

        path: str = os.path.join(tmpdir, "report.txt")
        check("report.txt exists", os.path.exists(path))
        with open(path, encoding="utf-8") as fh:
            content: str = fh.read()
        check("report has pages_crawled", "pages_crawled: 5" in content)
        check("report has time", "time_seconds: 12.5" in content)
    finally:
        shutil.rmtree(tmpdir)


def test_organizer_slug() -> None:
    """Slug generation produces safe filesystem identifiers."""
    section("Organizer - slug generation")

    tmpdir: str = tempfile.mkdtemp()
    try:
        organizer: FileOrganizer = FileOrganizer(tmpdir)
        slug: str = organizer._slug("https://example.com/path/to/page")
        check("slug generated", len(slug) > 0)
        check("slug is alphanumeric + underscore", slug.replace("_", "").isalnum())
    finally:
        shutil.rmtree(tmpdir)


def test_organizer_name_dedup() -> None:
    """Filenames are deduplicated via a counter suffix."""
    section("Organizer - filename deduplication")

    tmpdir: str = tempfile.mkdtemp()
    try:
        organizer: FileOrganizer = FileOrganizer(tmpdir)
        name1: str = organizer._name("https://example.com/page", ".txt")
        name2: str = organizer._name("https://example.com/page", ".txt")
        check("first name has no suffix", name1 == "example.com_page.txt" or "_1" not in name1)
        check("second name differs", name2 != name1)
    finally:
        shutil.rmtree(tmpdir)


# ---------------------------------------------------------------------------
# Integration (no network)
# ---------------------------------------------------------------------------


def test_integration_factory_to_organizer() -> None:
    """End-to-end: factory produces a page that organizer can persist."""
    section("Integration - factory -> organizer")

    tmpdir: str = tempfile.mkdtemp()
    try:
        factory: PageFactory = PageFactory()
        organizer: FileOrganizer = FileOrganizer(tmpdir)

        html: str = '<html><head><title>Test Article</title></head><body><p>Hello world</p></body></html>'
        page = factory.create("https://example.com/test", html, 0)
        organizer.save(page)

        articles: List[str] = os.listdir(os.path.join(tmpdir, "articles"))
        check("article saved via integration", len(articles) == 1)
    finally:
        shutil.rmtree(tmpdir)


def test_integration_graph_to_pagerank() -> None:
    """End-to-end: SiteGraph feeds into PageRank calculation."""
    section("Integration - SiteGraph -> PageRank")

    graph = SiteGraph()
    graph.from_dict({
        "https://a.com": ["https://a.com/b", "https://a.com/c"],
        "https://a.com/b": ["https://a.com/c"],
        "https://a.com/c": ["https://a.com"],
    })
    ranked: List[Tuple[str, float]] = calculate_pagerank(graph.to_dict())

    check("3 pages ranked", len(ranked) == 3)
    check("all URLs present", all(url in graph.nodes() for url, _ in ranked))


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def run_all() -> bool:
    """Execute every test function and report the summary."""
    setup_logging("./test_archive")
    log = get_logger("test")
    log.info("Starting test suite")

    test_parser_basic()
    test_parser_empty_html()
    test_parser_malformed()
    test_factory_article()
    test_factory_product()
    test_factory_gallery()
    test_factory_product_takes_priority()
    test_factory_empty_html()
    test_models_webpage_info()
    test_models_product_price_extraction()
    test_models_product_no_price()
    test_pagerank_simple()
    test_pagerank_dangling_node()
    test_pagerank_empty()
    test_pagerank_single_node()
    test_pagerank_invalid_damping()
    test_pagerank_external_links_ignored()
    test_sitegraph()
    test_security_domain_restriction()
    test_security_visit_tracking()
    test_organizer_save_article()
    test_organizer_save_product()
    test_organizer_write_sitemap()
    test_organizer_write_pagerank()
    test_organizer_write_report()
    test_organizer_slug()
    test_organizer_name_dedup()
    test_integration_factory_to_organizer()
    test_integration_graph_to_pagerank()

    print(f"\n{'=' * 60}")
    print(f"RESULTS: {_passed} passed, {_failed} failed, {_passed + _failed} total")
    print("=" * 60)

    log.info(f"Test suite finished: {_passed} passed, {_failed} failed")
    return _failed == 0


if __name__ == "__main__":
    ok: bool = run_all()
    exit(0 if ok else 1)
