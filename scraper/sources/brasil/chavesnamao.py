"""Chaves na Mão — listados vía HTTP."""

from typing import Dict, List

from bs4 import BeautifulSoup

from ._base import BrasilPortalScraper
from ._helpers import extract_chavesnamao_listings
from ...regions import get_region_config


class ChavesNaMaoScraper(BrasilPortalScraper):
    name = "chavesnamao"
    base_url = get_region_config("brasil")["portal_urls"]["chavesnamao"]

    def _parse_listing_page(self, soup: BeautifulSoup) -> List[Dict]:
        return extract_chavesnamao_listings(soup, self.base_url)