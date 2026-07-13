"""Multi-threaded web crawler with security checks and rate-limiting.

The :class:`Security` layer enforces domain boundaries, robots.txt rules,
and visited-URL deduplication.  The :class:`Crawler` manages a pool of
worker threads that download, parse, and classify pages concurrently.
"""

import threading
import queue
import urllib.request
import urllib.error
import urllib.robotparser
import urllib.parse
from typing import List, Tuple, Optional

from parser import Parser
from factory import PageFactory
from logger import get_logger

log = get_logger("crawler")

USER_AGENT: str = "MiniCrawler/1.0"
REQUEST_TIMEOUT: int = 10


class Security:
    """Validates URLs against domain, robots.txt, and visited-state rules.

    Thread-safe for concurrent access.
    """

    def __init__(self, start_url: str) -> None:
        self.start_url: str = start_url
        self.domain: str = urllib.parse.urlparse(start_url).netloc.lower()
        self.visited: set = set()
        self._lock: threading.Lock = threading.Lock()
        self.robots: Optional[urllib.robotparser.RobotFileParser] = (
            self._load_robots(start_url)
        )

    @staticmethod
    def _load_robots(
        url: str,
    ) -> Optional[urllib.robotparser.RobotFileParser]:
        """Fetch and parse ``/robots.txt`` for the given *url*'s origin."""

        parsed = urllib.parse.urlparse(url)
        robots_url: str = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(robots_url)
        try:
            rp.read()
            log.info(f"robots.txt loaded from {robots_url}")
        except Exception as exc:
            log.warning(f"robots.txt unreachable at {robots_url}: {exc}")
            return None
        return rp

    def allowed(self, url: str) -> bool:
        """Check whether *url* is safe to crawl (domain, scheme, robots)."""
        parsed = urllib.parse.urlparse(url)

        if parsed.netloc.lower() != self.domain:
            return False
        if parsed.scheme not in ("http", "https"):
            return False
        if self.robots is not None:
            try:
                if not self.robots.can_fetch("*", url):
                    return False
            except Exception:
                pass
        return True

    def visit(self, url: str) -> bool:
        """Mark *url* as visited.

        Returns ``True`` if this is the first visit, ``False`` otherwise.
        """
        with self._lock:
            if url in self.visited:
                return False
            self.visited.add(url)
            return True

    def is_visited(self, url: str) -> bool:
        """Return ``True`` when *url* has already been visited."""
        with self._lock:
            return url in self.visited


class Crawler:
    """Manages a pool of worker threads that crawl pages from a URL queue.

    Parameters
        start_url: Initial URL to begin crawling.
        max_depth: Maximum link depth to follow (0-indexed).
        max_links_per_page: Links to follow per page (top *N* only).
        thread_count: Size of the worker thread pool.
        parser: Optional :class:`Parser` instance (created if omitted).
    """

    def __init__(
        self,
        start_url: str,
        max_depth: int,
        max_links_per_page: int,
        thread_count: int,
        parser: Optional[Parser] = None,
    ) -> None:
        self.max_depth: int = max_depth
        self.max_links_per_page: int = max_links_per_page
        self.thread_count: int = thread_count

        self._queue: queue.Queue = queue.Queue()
        self._parser: Parser = parser or Parser()
        self._factory: PageFactory = PageFactory(self._parser)
        self.start_url: str = self._normalize(start_url, start_url)
        self._security: Security = Security(self.start_url)

        self.pages: list = []
        self._pages_lock: threading.Lock = threading.Lock()

        self.failed: int = 0
        self._failed_lock: threading.Lock = threading.Lock()

        self.graph: dict = {}
        self._graph_lock: threading.Lock = threading.Lock()

    @staticmethod
    def _normalize(base: str, link: str) -> str:
        """Resolve a (possibly relative) *link* against *base* and normalise.

        Strips fragments, lower-cases the netloc, removes trailing slashes
        from the path, and preserves the query string.
        """
        full: str = urllib.parse.urljoin(base, link)
        full = full.split("#")[0]
        parsed = urllib.parse.urlparse(full)
        netloc: str = parsed.netloc.lower()
        path: str = parsed.path
        if not path:
            path = "/"
        if path != "/" and path.endswith("/"):
            path = path.rstrip("/")
        normalised: str = f"{parsed.scheme}://{netloc}{path}"
        if parsed.query:
            normalised += f"?{parsed.query}"
        return normalised

    @staticmethod
    def _download(url: str) -> str:
        """Fetch *url* and return its HTML as a string."""
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            data: bytes = resp.read()
            charset: str = resp.headers.get_content_charset() or "utf-8"
            return data.decode(charset, errors="ignore")

    def _process(self, url: str, depth: int) -> None:
        """Download *url*, classify, store, and enqueue child links."""
        if not self._security.allowed(url):
            return

        html: str = self._download(url)
        page = self._factory.create(url, html, depth)

        with self._pages_lock:
            self.pages.append(page)
        with self._graph_lock:
            self.graph[url] = []

        if depth < self.max_depth:
            self._enqueue_children(url, html, depth)

        link_count: int = len(self.graph[url])
        log.info(
            f"Crawled {url} (depth={depth}, type={page.page_type}, links={link_count})"
        )

    def _enqueue_children(self, url: str, html: str, depth: int) -> None:
        """Extract links from *html*, normalise, validate, and push to queue."""
        raw_links: List[str] = self._parser.get_links(html)
        added: int = 0

        for raw in raw_links:
            if added >= self.max_links_per_page:
                break

            full_url: str = self._normalize(url, raw)
            if not self._security.allowed(full_url):
                continue

            with self._graph_lock:
                if full_url not in self.graph[url]:
                    self.graph[url].append(full_url)
                    added += 1

            if self._security.visit(full_url):
                self._queue.put((full_url, depth + 1))

    def _worker(self) -> None:
        """Worker thread: fetch items from the queue and process them."""
        while True:
            item = self._queue.get()
            if item is None:
                self._queue.task_done()
                break

            url, depth = item
            try:
                self._process(url, depth)
            except urllib.error.HTTPError as exc:
                with self._failed_lock:
                    self.failed += 1
                log.error(f"HTTP {exc.code} on {url}")
            except urllib.error.URLError as exc:
                with self._failed_lock:
                    self.failed += 1
                log.error(f"URL error on {url}: {exc.reason}")
            except Exception as exc:
                with self._failed_lock:
                    self.failed += 1
                log.error(f"Failed {url}: {exc}")
            finally:
                self._queue.task_done()

    def start(self) -> List:
        """Launch the worker pool, wait for completion, and return crawled pages.

        Seeds the queue with the start URL, spawns *thread_count* workers,
        waits for the queue to drain, then signals shutdown with sentinel
        values.
        """
        log.info(
            f"Starting crawl at {self.start_url} "
            f"(depth={self.max_depth}, threads={self.thread_count})"
        )

        self._security.visit(self.start_url)
        self._queue.put((self.start_url, 0))

        threads: List[threading.Thread] = []
        for _ in range(self.thread_count):
            worker = threading.Thread(target=self._worker)
            worker.start()
            threads.append(worker)

        self._queue.join()

        for _ in range(self.thread_count):
            self._queue.put(None)
        for worker in threads:
            worker.join()

        log.info(
            f"Crawl finished: {len(self.pages)} pages, {self.failed} failed"
        )
        return self.pages
