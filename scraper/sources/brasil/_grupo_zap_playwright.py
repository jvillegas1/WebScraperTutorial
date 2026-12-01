"""Playwright estilo Zonaprop para portales Grupo ZAP / Navent (BR)."""

from typing import Any, Dict, List, Optional

import structlog
from bs4 import BeautifulSoup

from ..base_scraper import PlaywrightBaseScraper
from ._base import BrasilPortalScraper
from ._helpers import extract_grupo_zap_listings, extract_imovelweb_listings, extract_json_ld_zap

logger = structlog.get_logger(__name__)

COOKIE_SELECTORS = (
    "#onetrust-accept-btn-handler",
    'button:has-text("Aceitar")',
    'button:has-text("Aceitar todos")',
    'button:has-text("Concordo")',
    'button:has-text("Aceito")',
)


class GrupoZapPlaywrightScraper(PlaywrightBaseScraper, BrasilPortalScraper):
    """Navegador con Edge, scroll, cookies y parse en caché por página."""

    item_selectors = ['article', 'li[data-id]', '[data-testid*="card"]']
    _page_listings_cache: Optional[List[Dict[str, Any]]] = None
    use_imovelweb_parser = False

    def __init__(self, config=None):
        super().__init__(config)
        self._page_listings_cache = None

    async def _init_browser(self):
        headless = self.config.get("br_headless", False)
        channel = self.config.get("br_browser_channel", "msedge")
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        launch_kwargs = {
            "headless": headless,
            "args": ["--disable-blink-features=AutomationControlled"],
        }
        try:
            self._browser = await self._playwright.chromium.launch(
                channel=channel,
                **launch_kwargs,
            )
        except Exception as e:
            logger.warning("br_channel_fallback", channel=channel, error=str(e))
            self._browser = await self._playwright.chromium.launch(**launch_kwargs)

        self._context = await self._browser.new_context(
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            user_agent=self._get_headers()["User-Agent"],
            viewport={"width": 1920, "height": 1080},
            ignore_https_errors=True,
        )
        self._page = await self._context.new_page()
        await self._page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        logger.info(
            "playwright_browser_initialized",
            scraper=self.name,
            channel=channel,
            headless=headless,
        )

        try:
            await self._page.goto(
                self.base_url,
                wait_until="domcontentloaded",
                timeout=self.config.get("timeout", 90) * 1000,
            )
            await self._page.wait_for_timeout(1500)
            await self._sync_cookies_to_session()
        except Exception as e:
            logger.warning("br_warmup_failed", scraper=self.name, error=str(e))

    async def _sync_cookies_to_session(self):
        if not self._context:
            return
        cookies = await self._context.cookies()
        for cookie in cookies:
            self.session.cookies.set(
                cookie["name"],
                cookie["value"],
                domain=cookie.get("domain"),
                path=cookie.get("path") or "/",
            )

    async def _dismiss_cookie_banner(self):
        if not self._page:
            return
        for sel in COOKIE_SELECTORS:
            try:
                btn = self._page.locator(sel).first
                if await btn.count() and await btn.is_visible():
                    await btn.click(timeout=2500)
                    break
            except Exception:
                continue

    async def _get_page_content(self, url: str) -> Optional[str]:
        if self._page is None:
            await self._init_browser()
        if self._request_count > 0:
            self._delay()
        self._request_count += 1

        timeout_ms = self.config.get("timeout", 90) * 1000
        wait_until = self.config.get("playwright_wait_until", "domcontentloaded")

        try:
            await self._page.goto(url, wait_until=wait_until, timeout=timeout_ms)
            await self._dismiss_cookie_banner()
            try:
                await self._page.wait_for_selector(
                    'a[href*="id-"], a[href*="/propriedades/"], article',
                    timeout=self.config.get("br_playwright_wait_ms", 12000),
                )
            except Exception:
                pass

            for _ in range(4):
                await self._page.mouse.wheel(0, 2000)
                await self._page.wait_for_timeout(600)

            await self._page.wait_for_timeout(
                self.config.get("playwright_render_wait_ms", 2500)
            )
            await self._sync_cookies_to_session()
            return await self._page.content()
        except Exception as e:
            logger.error("playwright_error", url=url, error=str(e), scraper=self.name)
            return None

    def _extract_listings_from_html(self, html: str, page_url: str) -> List[Dict[str, Any]]:
        soup = BeautifulSoup(html, "lxml")
        listings: List[Dict[str, Any]] = []

        if self.use_imovelweb_parser:
            listings = extract_imovelweb_listings(soup, self.base_url)

        if not listings:
            listings = extract_grupo_zap_listings(soup, self.base_url, source=self.name)

        if not listings:
            listings = extract_json_ld_zap(soup, self.base_url, source=self.name)

        if not listings:
            logger.warning(
                "br_empty_page",
                scraper=self.name,
                url=page_url,
                html_len=len(html),
                title=(soup.title.get_text(strip=True) if soup.title else "")[:120],
            )
        else:
            logger.info(
                "br_listings_extracted",
                scraper=self.name,
                url=page_url,
                count=len(listings),
            )
        return listings

    async def _get_soup_async(self, url: str) -> Optional[BeautifulSoup]:
        content = await self._get_page_content(url)
        if content is None:
            self._page_listings_cache = []
            return None
        self._page_listings_cache = self._extract_listings_from_html(content, url)
        return BeautifulSoup(content, "lxml")

    def _parse_listing_page(self, soup: BeautifulSoup) -> List[Dict]:
        if self._page_listings_cache is not None:
            cached = self._page_listings_cache
            self._page_listings_cache = None
            return cached
        return self._extract_listings_from_html(str(soup), "")