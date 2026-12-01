"""QuintoAndar — requiere Playwright (listados hidratados no siempre en HTML estático)."""

from typing import Dict, List, Optional

import structlog
from bs4 import BeautifulSoup

from ..base_scraper import PlaywrightBaseScraper
from ._base import BrasilPortalScraper
from ._helpers import extract_quintoandar_listings
from ...regions import get_region_config

logger = structlog.get_logger(__name__)


class QuintoAndarScraper(PlaywrightBaseScraper, BrasilPortalScraper):
    name = "quintoandar"
    base_url = get_region_config("brasil")["portal_urls"]["quintoandar"]

    async def _init_browser(self):
        await PlaywrightBaseScraper._init_browser(self)
        try:
            await self._page.goto(
                self.base_url,
                wait_until="domcontentloaded",
                timeout=self.config.get("timeout", 60) * 1000,
            )
            await self._page.wait_for_timeout(2000)
        except Exception as e:
            logger.warning("quintoandar_warmup_failed", error=str(e))

    async def _get_page_content(self, url: str) -> Optional[str]:
        content = await super()._get_page_content(url)
        if self._page is None:
            return content
        try:
            await self._page.wait_for_selector(
                'a[href*="/imovel/"], [class*="Card"], article',
                timeout=self.config.get("br_playwright_wait_ms", 8000),
            )
        except Exception:
            pass
        await self._page.wait_for_timeout(
            self.config.get("playwright_render_wait_ms", 2000)
        )
        return await self._page.content()

    def _parse_listing_page(self, soup: BeautifulSoup) -> List[Dict]:
        return extract_quintoandar_listings(soup, "https://www.quintoandar.com.br")