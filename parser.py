"""HTML parsing via a pluggable strategy pattern.

The library provides two strategies:

* :class:`RegexStrategy` - pure ``re``-based extraction (zero
  dependencies, sufficient for most pages).
* :class:`BeautifulSoupStrategy` - uses *BeautifulSoup* for more robust
  parsing when it is available.

The :class:`Parser` facade defaults to :class:`RegexStrategy`.
"""

import re
from abc import ABC, abstractmethod
from typing import List


class ParseStrategy(ABC):
    """Interface for HTML content extraction."""

    @abstractmethod
    def get_title(self, html: str) -> str:
        """Extract the page title from *html*."""

    @abstractmethod
    def get_links(self, html: str) -> List[str]:
        """Extract all ``href`` attribute values from ``<a>`` tags."""

    @abstractmethod
    def get_images(self, html: str) -> List[str]:
        """Extract all ``src`` attribute values from ``<img>`` tags."""

    @abstractmethod
    def get_text(self, html: str) -> str:
        """Strip tags and return readable body text."""


class RegexStrategy(ParseStrategy):
    """Parse HTML with regular expressions.  Lightweight and dependency-free."""

    def get_title(self, html: str) -> str:
        """Return the ``<title>`` content, collapsed whitespace."""
        match = re.search(
            r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL
        )
        if not match:
            return ""
        return re.sub(r"\s+", " ", match.group(1)).strip()

    def get_links(self, html: str) -> List[str]:
        """Return all href values from ``<a>`` tags (quoted)."""
        return re.findall(
            r"<a[^>]+href=[\"']([^\"']+)[\"']", html, re.IGNORECASE
        )

    def get_images(self, html: str) -> List[str]:
        """Return all src values from ``<img>`` tags (quoted)."""
        return re.findall(
            r"<img[^>]+src=[\"']([^\"']+)[\"']", html, re.IGNORECASE
        )

    def get_text(self, html: str) -> str:
        """Strip script/style tags and all remaining HTML, collapse whitespace."""
        text: str = re.sub(
            r"<script.*?</script>", " ", html, flags=re.IGNORECASE | re.DOTALL
        )
        text = re.sub(
            r"<style.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL
        )
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()


class BeautifulSoupStrategy(ParseStrategy):
    """Parse HTML with BeautifulSoup.  Requires ``bs4`` installed."""

    def _get_soup(self, html: str):
        """Return a cached BeautifulSoup instance for the given HTML."""
        if not hasattr(self, "_current_html") or self._current_html != html:
            from bs4 import BeautifulSoup

            self._current_html = html
            self._soup = BeautifulSoup(html, "html.parser")
        return self._soup

    def get_title(self, html: str) -> str:
        """Return the ``<title>`` text, whitespace-normalised."""
        soup = self._get_soup(html)
        if soup.title and soup.title.string:
            return " ".join(soup.title.string.split())
        return ""

    def get_links(self, html: str) -> List[str]:
        """Return all ``href`` values from ``<a>`` tags."""
        return [a["href"] for a in self._get_soup(html).find_all("a", href=True)]

    def get_images(self, html: str) -> List[str]:
        """Return all ``src`` values from ``<img>`` tags."""
        return [
            img["src"] for img in self._get_soup(html).find_all("img", src=True)
        ]

    def get_text(self, html: str) -> str:
        """Strip script/style tags, then return the rendered text."""
        soup = self._get_soup(html)
        for tag in soup(["script", "style"]):
            tag.extract()
        text: str = soup.get_text(separator=" ")
        return " ".join(text.split())


class Parser:
    """Facade wrapping a :class:`ParseStrategy`.

    Defaults to :class:`RegexStrategy` when no strategy is supplied.
    """

    def __init__(self, strategy: ParseStrategy | None = None) -> None:
        self.strategy: ParseStrategy = strategy or RegexStrategy()

    def get_title(self, html: str) -> str:
        """Delegate title extraction to the selected strategy."""
        return self.strategy.get_title(html)

    def get_links(self, html: str) -> List[str]:
        """Delegate link extraction to the selected strategy."""
        return self.strategy.get_links(html)

    def get_images(self, html: str) -> List[str]:
        """Delegate image extraction to the selected strategy."""
        return self.strategy.get_images(html)

    def get_text(self, html: str) -> str:
        """Delegate text extraction to the selected strategy."""
        return self.strategy.get_text(html)
