"""Factory for classifying and instantiating :class:`WebPage` subclasses.

The :class:`PageFactory` examines parsed content and decides whether a
page is an article, product listing, or gallery.
"""

from typing import Optional

from models import ArticlePage, ProductPage, GalleryPage, WebPage
from parser import Parser


class PageFactory:
    """Creates the appropriate :class:`WebPage` subclass based on content rules.

    Rules
        * If the text contains the word "price" -> :class:`ProductPage`.
        * If the page has more than 5 images -> :class:`GalleryPage`.
        * Otherwise -> :class:`ArticlePage`.
    """

    PRODUCT_KEYWORD: str = "price"
    MIN_GALLERY_IMAGES: int = 5

    def __init__(self, parser: Optional[Parser] = None) -> None:
        self.parser: Parser = parser or Parser()

    def create(self, url: str, html: str, depth: int) -> WebPage:
        """Parse *html* and return the matching page type.

        The returned page will already have been parsed (``.parse()`` is
        called internally).
        """
        image_count: int = len(self.parser.get_images(html))
        text: str = self.parser.get_text(html).lower()

        if self.PRODUCT_KEYWORD in text:
            page: WebPage = ProductPage(url, html, depth, self.parser)
        elif image_count > self.MIN_GALLERY_IMAGES:
            page = GalleryPage(url, html, depth, self.parser)
        else:
            page = ArticlePage(url, html, depth, self.parser)

        page.parse()
        return page
