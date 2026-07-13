"""Web page model hierarchy used throughout the crawler.

Defines the base :class:`WebPage` and its specialised subclasses
:class:`ArticlePage`, :class:`ProductPage`, and :class:`GalleryPage`.
Each page holds parsed metadata extracted from raw HTML.
"""

import re
from typing import List, Dict, Optional

from parser import Parser


class WebPage:
    """Base representation of a crawled web page.

    Stores the raw HTML, parsed title / text / links / images, and the
    crawl depth at which the page was discovered.  Uses a shared default
    parser when none is provided.
    """

    _default_parser: Optional[Parser] = None

    def __init__(
        self,
        url: str,
        html: str,
        depth: int,
        parser: Optional[Parser] = None,
    ) -> None:
        self.url: str = url
        self.html: str = html
        self.depth: int = depth

        self.title: str = ""
        self.text: str = ""
        self.links: List[str] = []
        self.images: List[str] = []
        self.page_type: str = "webpage"

        self.parser: Parser = parser or self._get_default_parser()

    @classmethod
    def _get_default_parser(cls) -> Parser:
        """Lazy-create a shared parser instance used by all pages."""
        if cls._default_parser is None:
            cls._default_parser = Parser()
        return cls._default_parser

    def parse(self) -> None:
        """Fill title, links, images and text from the stored HTML."""
        self.title = self.parser.get_title(self.html)
        self.links = self.parser.get_links(self.html)
        self.images = self.parser.get_images(self.html)
        self.text = self.parser.get_text(self.html)

    def info(self) -> Dict[str, object]:
        """Return a compact summary of the page."""
        return {
            "url": self.url,
            "depth": self.depth,
            "type": self.page_type,
            "title": self.title,
            "links": len(self.links),
            "images": len(self.images),
        }


class ArticlePage(WebPage):
    """A content-oriented page (the default classification)."""

    def __init__(
        self, url: str, html: str, depth: int, parser: Optional[Parser] = None
    ) -> None:
        super().__init__(url, html, depth, parser)
        self.page_type = "article"


class ProductPage(WebPage):
    """A page containing product/pricing information."""

    def __init__(
        self, url: str, html: str, depth: int, parser: Optional[Parser] = None
    ) -> None:
        super().__init__(url, html, depth, parser)
        self.page_type = "product"
        self.price: Optional[str] = None

    def parse(self) -> None:
        """Parse page content and attempt to extract a price."""
        super().parse()
        self._extract_price()

    def _extract_price(self) -> Optional[str]:
        """Search the page text for a price pattern (price/cost/$)."""
        match = re.search(
            r"(?:price|cost|\$)\s*[:\-]?\s*([0-9]+(?:[.,][0-9]{2})?)",
            self.text,
            re.IGNORECASE,
        )
        if match:
            self.price = match.group(1)
        return self.price


class GalleryPage(WebPage):
    """A media-heavy page with a large number of images."""

    def __init__(
        self, url: str, html: str, depth: int, parser: Optional[Parser] = None
    ) -> None:
        super().__init__(url, html, depth, parser)
        self.page_type = "gallery"
