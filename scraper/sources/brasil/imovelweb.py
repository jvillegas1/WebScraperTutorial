"""ImovelWeb (Navent BR) — Playwright + captura bsre / v3/postings."""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import structlog
from bs4 import BeautifulSoup

from ..base_scraper import PlaywrightBaseScraper
from ._base import BrasilPortalScraper
from ._helpers import (
    extract_grupo_zap_listings,
    extract_imovelweb_listings,
    extract_json_ld_zap,
    is_cloudflare_challenge,
    navent_postings_to_listings,
)
from ._grupo_zap_playwright import COOKIE_SELECTORS
from ._playwright_stealth import BROWSER_ARGS, STEALTH_INIT_SCRIPT, resolve_user_data_dir
from .imovelweb_api import (
    IMOVELWEB_API_BASE,
    IMOVELWEB_ORIGIN,
    IMOVELWEB_SUGGEST_URLS,
)
from .imovelweb_mapper import (
    build_search_parameters,
    listing_path_from_url,
    location_query_for_city,
)
from ...regions import get_region_config
from ..argentina.zonaprop_api import (
    extract_search_parameters_from_html,
    fetch_postings_page,
    parse_api_postings_payload,
    resolve_location_id,
    search_parameters_from_api_url,
)

logger = structlog.get_logger(__name__)


class ImovelWebScraper(PlaywrightBaseScraper, BrasilPortalScraper):
    name = "imovelweb"
    base_url = get_region_config("brasil")["portal_urls"]["imovelweb"]
    item_selectors = ['article', '[data-testid*="card"]', 'a[href*="/propriedades/"]']
    _use_persistent_context = False

    def __init__(self, config=None):
        super().__init__(config)
        self._page_listings_cache: Optional[List[Dict[str, Any]]] = None
        self._api_auth_headers: Dict[str, str] = {}
        self._search_parameters: Optional[str] = None
        self._network_postings: List[dict] = []
        self._cloudflare_blocked = False
        self._session_cf_blocked = False
        self._cf_session_ready = False
        self._playwright_keep_alive = True

    async def _init_browser(self):
        if self._page is not None:
            return

        cdp = self.config.get("br_cdp_endpoint")
        if cdp:
            await self._init_browser_cdp(cdp)
            await self._bootstrap_cloudflare_session()
            return

        user_data_dir = resolve_user_data_dir(self.config.get("br_browser_user_data_dir"))
        headless = self.config.get("br_headless", False)
        channel = self.config.get("br_browser_channel", "msedge")
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        launch_kwargs = {
            "headless": headless,
            "args": list(BROWSER_ARGS),
        }

        if user_data_dir:
            ud = Path(user_data_dir).expanduser()
            ud.mkdir(parents=True, exist_ok=True)
            self._use_persistent_context = True
            try:
                self._context = await self._playwright.chromium.launch_persistent_context(
                    str(ud),
                    channel=channel,
                    locale="pt-BR",
                    timezone_id="America/Sao_Paulo",
                    user_agent=self._get_headers()["User-Agent"],
                    viewport={"width": 1920, "height": 1080},
                    ignore_https_errors=True,
                    **launch_kwargs,
                )
            except Exception as e:
                logger.warning("imovelweb_persistent_fallback", error=str(e))
                self._use_persistent_context = False
                self._browser = await self._playwright.chromium.launch(
                    channel=channel,
                    **launch_kwargs,
                )
                self._context = await self._browser.new_context(
                    locale="pt-BR",
                    timezone_id="America/Sao_Paulo",
                    user_agent=self._get_headers()["User-Agent"],
                    viewport={"width": 1920, "height": 1080},
                    ignore_https_errors=True,
                )
            self._page = self._context.pages[0] if self._context.pages else await self._context.new_page()
        else:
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

        await self._page.add_init_script(STEALTH_INIT_SCRIPT)
        logger.info(
            "playwright_browser_initialized",
            scraper=self.name,
            channel=channel,
            headless=headless,
            persistent=self._use_persistent_context,
            user_data_dir=user_data_dir if user_data_dir else None,
        )

        await self._bootstrap_cloudflare_session()

    async def _init_browser_cdp(self, endpoint: str) -> None:
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.connect_over_cdp(endpoint)
        self._context = self._browser.contexts[0] if self._browser.contexts else await self._browser.new_context()
        self._page = self._context.pages[0] if self._context.pages else await self._context.new_page()
        self._use_persistent_context = False
        await self._page.add_init_script(STEALTH_INIT_SCRIPT)
        logger.info("imovelweb_cdp_connected", endpoint=endpoint)

    async def _has_cf_clearance(self) -> bool:
        if not self._context:
            return False
        cookies = await self._context.cookies(self.base_url)
        return any(c.get("name") == "cf_clearance" for c in cookies)

    async def _bootstrap_cloudflare_session(self) -> None:
        """Una sola espera larga en homepage: Turnstile / cf_clearance."""
        timeout_ms = self.config.get("timeout", 90) * 1000
        boot_wait = int(self.config.get("br_cf_boot_wait_seconds", 120))
        try:
            await self._page.goto(
                self.base_url,
                wait_until="domcontentloaded",
                timeout=timeout_ms,
            )
            if await self._has_cf_clearance():
                self._cf_session_ready = True
                await self._sync_cookies_to_session()
                return

            for i in range(boot_wait):
                html = await self._page.content()
                title = await self._page.title()
                if not is_cloudflare_challenge(html, title) and len(html) > 100_000:
                    self._cf_session_ready = True
                    break
                if await self._has_cf_clearance():
                    self._cf_session_ready = True
                    break
                if i > 0 and i % 30 == 0 and not self.config.get("br_headless", False):
                    logger.info(
                        "imovelweb_cf_waiting",
                        seconds_left=boot_wait - i,
                        hint="Complete Cloudflare/Turnstile en la ventana del navegador",
                    )
                if i == 15 and is_cloudflare_challenge(html, title):
                    try:
                        await self._page.reload(wait_until="domcontentloaded", timeout=timeout_ms)
                    except Exception:
                        pass
                await self._page.wait_for_timeout(1000)

            if self._cf_session_ready:
                logger.info("imovelweb_cf_session_ready")
            else:
                logger.warning(
                    "imovelweb_cf_boot_unresolved",
                    hint="Perfil persistente en data/playwright-imovelweb-edge; o br_cdp_endpoint a Edge con remote-debugging",
                )
            await self._sync_cookies_to_session()
        except Exception as e:
            logger.warning("imovelweb_warmup_failed", error=str(e))

    async def _close_browser(self):
        if self._use_persistent_context:
            if self._page:
                await self._page.close()
            if self._context:
                await self._context.close()
            if self._playwright:
                await self._playwright.stop()
            self._page = None
            self._context = None
            self._browser = None
            self._playwright = None
            return
        await PlaywrightBaseScraper._close_browser(self)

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

    async def _wait_past_cloudflare(self) -> Tuple[str, str]:
        if self._cf_session_ready or await self._has_cf_clearance():
            self._cf_session_ready = True
        if self._session_cf_blocked:
            html = await self._page.content()
            return html, await self._page.title()

        max_wait = 8 if self._session_cf_blocked else int(self.config.get("br_cf_wait_seconds", 90))
        html = await self._page.content()
        title = await self._page.title()
        for _ in range(max_wait):
            if not is_cloudflare_challenge(html, title) and len(html) > 80_000:
                return html, title
            if await self._has_cf_clearance():
                self._cf_session_ready = True
                return html, title
            await self._page.wait_for_timeout(1000)
            html = await self._page.content()
            title = await self._page.title()
        self._cloudflare_blocked = is_cloudflare_challenge(html, title)
        if self._cloudflare_blocked:
            self._session_cf_blocked = True
            logger.warning(
                "imovelweb_cloudflare_blocked",
                title=title[:80],
                html_len=len(html),
                hint="Abra Edge/IMovelWeb y pase el reto; perfil en data/playwright-imovelweb-edge",
            )
        return html, title

    def _location_id_for_target(self) -> Optional[str]:
        loc = self.config.get("current_location") or {}
        loc_id = loc.get("imovelweb_location_id")
        if loc_id:
            return str(loc_id)
        return None

    def _resolve_search_parameters(self, page_url: str, html: str) -> Optional[str]:
        if self._search_parameters:
            return self._search_parameters
        sp = extract_search_parameters_from_html(html)
        if sp:
            return sp
        path = listing_path_from_url(page_url)
        loc_id = self._location_id_for_target()
        if not loc_id:
            loc = self.config.get("current_location") or {}
            query = location_query_for_city(
                loc.get("localidad", ""),
                loc.get("uf", ""),
            )
            loc_id = resolve_location_id(
                self.session,
                query,
                headers={**self._get_headers(), **self._api_auth_headers},
                timeout=self.config.get("timeout", 30),
                suggest_urls=IMOVELWEB_SUGGEST_URLS,
            )
        return build_search_parameters(path, location_id=loc_id)

    def _listings_from_sources(
        self,
        *,
        html: str,
        page_url: str,
        page_num: int,
    ) -> Tuple[List[Dict[str, Any]], str]:
        if self._network_postings:
            converted = navent_postings_to_listings(
                self._network_postings, self.base_url, self.name
            )
            if converted:
                return converted, "network"

        if self._cloudflare_blocked:
            return [], "cloudflare"

        soup = BeautifulSoup(html, "lxml")
        converted = extract_imovelweb_listings(soup, self.base_url)
        if converted:
            return converted, "html_dom"

        converted = extract_grupo_zap_listings(soup, self.base_url, source=self.name)
        if converted:
            return converted, "html_grupo"

        converted = extract_json_ld_zap(soup, self.base_url, source=self.name)
        if converted:
            return converted, "json_ld"

        search_params = self._resolve_search_parameters(page_url, html)
        if search_params:
            self._search_parameters = search_params
            api_items = fetch_postings_page(
                self.session,
                search_params,
                offset=max(0, (page_num - 1) * 30),
                headers={**self._get_headers(), **self._api_auth_headers},
                timeout=self.config.get("timeout", 30),
                api_base=IMOVELWEB_API_BASE,
                portal_origin=IMOVELWEB_ORIGIN,
            )
            converted = navent_postings_to_listings(api_items, self.base_url, self.name)
            if converted:
                return converted, "api"

        title = soup.title.get_text(strip=True) if soup.title else ""
        logger.warning(
            "br_empty_page",
            scraper=self.name,
            url=page_url,
            title=title[:120],
            html_len=len(html),
            cloudflare=self._cloudflare_blocked,
        )
        return [], "none"

    async def _get_page_content(self, url: str) -> Optional[str]:
        if self._page is None:
            await self._init_browser()
        if self._session_cf_blocked and not self._cf_session_ready:
            logger.debug("imovelweb_skip_url_cf_blocked", url=url)
            self._cloudflare_blocked = True
            return await self._page.content() if self._page else None
        if self._request_count > 0:
            self._delay()
        self._request_count += 1

        self._network_postings = []
        self._cloudflare_blocked = False

        async def on_response(response):
            req_url = response.url
            if "bsre.imovelweb.com.br" not in req_url and "v3/postings" not in req_url:
                return
            if response.status != 200:
                return
            try:
                sp = search_parameters_from_api_url(req_url)
                if sp:
                    self._search_parameters = sp
                req_headers = response.request.headers
                for key in ("authorization", "x-api-key", "x-client-id", "x-uuid"):
                    val = req_headers.get(key)
                    if val:
                        self._api_auth_headers[key] = val
                body = await response.json()
                items = parse_api_postings_payload(body)
                if items:
                    self._network_postings.extend(items)
                    logger.info(
                        "imovelweb_network_capture",
                        count=len(items),
                        total=len(self._network_postings),
                    )
            except Exception as e:
                logger.debug("imovelweb_network_parse_error", error=str(e))

        self._page.on("response", on_response)
        timeout_ms = self.config.get("timeout", 90) * 1000
        wait_until = self.config.get("playwright_wait_until", "domcontentloaded")

        try:
            await self._page.goto(url, wait_until=wait_until, timeout=timeout_ms)
            await self._dismiss_cookie_banner()
            await self._wait_past_cloudflare()

            try:
                await self._page.wait_for_selector(
                    'a[href*="/propriedades/"], a[href*="id-"], article',
                    timeout=self.config.get("br_playwright_wait_ms", 15000),
                )
            except Exception:
                pass

            for _ in range(4):
                await self._page.mouse.wheel(0, 2000)
                await self._page.wait_for_timeout(600)

            await self._page.wait_for_timeout(
                self.config.get("playwright_render_wait_ms", 3000)
            )
            await self._sync_cookies_to_session()
            return await self._page.content()
        except Exception as e:
            logger.error("playwright_error", url=url, error=str(e), scraper=self.name)
            return None
        finally:
            try:
                self._page.remove_listener("response", on_response)
            except Exception:
                pass

    async def _get_soup_async(self, url: str) -> Optional[BeautifulSoup]:
        page_num = 1
        m = re.search(r"-pagina-(\d+)\.html", url)
        if m:
            page_num = int(m.group(1))

        if page_num == 1:
            self._search_parameters = None
            self._network_postings = []

        if page_num > 1 and self._search_parameters and not self._cloudflare_blocked:
            api_items = fetch_postings_page(
                self.session,
                self._search_parameters,
                offset=(page_num - 1) * 30,
                headers={**self._get_headers(), **self._api_auth_headers},
                timeout=self.config.get("timeout", 30),
                api_base=IMOVELWEB_API_BASE,
                portal_origin=IMOVELWEB_ORIGIN,
            )
            listings = navent_postings_to_listings(api_items, self.base_url, self.name)
            self._page_listings_cache = listings
            logger.info(
                "imovelweb_page_extract",
                source="api_pagination",
                listing_count=len(listings),
                url=url,
            )
            return BeautifulSoup("<html></html>", "lxml")

        content = await self._get_page_content(url)
        if content is None:
            self._page_listings_cache = []
            return None

        listings, source = self._listings_from_sources(
            html=content,
            page_url=url,
            page_num=page_num,
        )
        if not listings and (
            self._cf_session_ready or self._api_auth_headers or self._cloudflare_blocked
        ):
            api_listings = await self._listings_from_browser_api_async(
                url, content, page_num
            )
            if api_listings:
                listings = api_listings
                source = "browser_api"
        self._page_listings_cache = listings
        logger.info(
            "imovelweb_page_extract",
            source=source,
            raw_count=len(self._network_postings),
            listing_count=len(listings),
            url=url,
        )
        return BeautifulSoup(content, "lxml")

    def _parse_listing_page(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        if self._page_listings_cache is not None:
            cached = self._page_listings_cache
            self._page_listings_cache = None
            return cached
        return extract_imovelweb_listings(soup, self.base_url)

    def _get_headers(self) -> Dict[str, str]:
        headers = super()._get_headers()
        headers["Referer"] = f"{self.base_url.rstrip('/')}/"
        headers["Origin"] = IMOVELWEB_ORIGIN
        headers.update(self._api_auth_headers)
        return headers

    async def _fetch_listings_via_browser_api(
        self, search_params: str, offset: int
    ) -> List[dict]:
        if not self._page or not search_params:
            return []
        try:
            result = await self._page.evaluate(
                """async ({ api, search, offset }) => {
                    const u = new URL(api);
                    u.searchParams.set('search.name', 'listing');
                    u.searchParams.set('paging.limit', '30');
                    u.searchParams.set('paging.offset', String(offset));
                    u.searchParams.set('search.parameters', search);
                    const r = await fetch(u.toString(), {
                        credentials: 'include',
                        headers: { Accept: 'application/json' },
                    });
                    if (!r.ok) return [];
                    const data = await r.json();
                    const pick = (x) => {
                        if (!x) return [];
                        if (Array.isArray(x)) return x;
                        for (const k of ['listPostings','list_postings','postings','items','results','content']) {
                            if (x[k]) { const f = pick(x[k]); if (f.length) return f; }
                        }
                        return [];
                    };
                    return pick(data);
                }""",
                {
                    "api": IMOVELWEB_API_BASE,
                    "search": search_params,
                    "offset": offset,
                },
            )
            return result if isinstance(result, list) else []
        except Exception as e:
            logger.debug("imovelweb_browser_api_error", error=str(e))
            return []

    async def _listings_from_browser_api_async(
        self, page_url: str, html: str, page_num: int
    ) -> List[Dict[str, Any]]:
        if self._cloudflare_blocked and not self._cf_session_ready:
            return []
        search_params = self._resolve_search_parameters(page_url, html)
        if not search_params:
            return []
        self._search_parameters = search_params
        items = await self._fetch_listings_via_browser_api(
            search_params, max(0, (page_num - 1) * 30)
        )
        return navent_postings_to_listings(items, self.base_url, self.name)

    def scrape(self, city: str = "", operation: str = "venta"):
        """Misma lógica que PlaywrightBaseScraper pero conserva el navegador entre operaciones."""
        import asyncio
        from datetime import datetime

        from ...parsers.property_parser import Property, PropertyParser

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        async def _async_scrape_all() -> List[Property]:
            if self._page is None:
                await self._init_browser()
            results: List[Property] = []
            self._start_time = datetime.now()
            self._request_count = 0
            targets = self._resolve_scrape_targets()
            saved_location = self.config.get("current_location")

            logger.info(
                "scraping_started",
                scraper=self.name,
                city=city,
                operation=operation,
                locations=len(targets),
            )

            for location in targets:
                if self._session_cf_blocked and not self._cf_session_ready:
                    logger.info(
                        "imovelweb_abort_remaining_locations",
                        reason="cloudflare",
                        skipped_from=location.get("localidad"),
                    )
                    break

                loc_op = location.get("operacion")
                if loc_op and PropertyParser.normalize_operation(operation) != loc_op:
                    continue
                self.config["current_location"] = location
                page = 1
                max_pages = self._pages_limit()
                loc_label = (
                    location.get("estado_provincia")
                    or location.get("sub_localidad")
                    or city
                    or "national"
                )

                while page <= max_pages:
                    url = self._resolve_search_url(city, operation, page)
                    soup = await self._get_soup_async(url)

                    if soup is None:
                        logger.warning(
                            "page_fetch_failed",
                            scraper=self.name,
                            page=page,
                            location=loc_label,
                        )
                        break

                    listings = self._parse_listing_page(soup)
                    if not listings:
                        logger.info(
                            "no_listings_on_page",
                            scraper=self.name,
                            page=page,
                            location=loc_label,
                            url=url,
                        )
                        if self._session_cf_blocked and not self._cf_session_ready:
                            break
                        break

                    page_valid = 0
                    for raw_data in listings:
                        try:
                            prop = self._parse_property_detail(raw_data)
                            if prop:
                                valid, _errors = PropertyParser.validate_property(prop)
                                if valid:
                                    prop.operacion = PropertyParser.normalize_operation(operation)
                                    if location:
                                        self._enrich_with_location(prop, location)
                                    results.append(prop)
                                    page_valid += 1
                        except Exception as e:
                            logger.error(
                                "property_parse_error",
                                scraper=self.name,
                                error=str(e),
                            )
                    logger.info(
                        "listings_parsed",
                        scraper=self.name,
                        page=page,
                        location=loc_label,
                        raw=len(listings),
                        valid=page_valid,
                    )

                    if not self._has_next_page(soup, page):
                        break
                    page += 1

            if saved_location is not None:
                self.config["current_location"] = saved_location
            else:
                self.config.pop("current_location", None)

            duration = (datetime.now() - self._start_time).total_seconds()
            logger.info(
                "scraping_completed",
                scraper=self.name,
                locations=len(targets),
                total_properties=len(results),
                duration_seconds=duration,
            )
            return results

        for prop in loop.run_until_complete(_async_scrape_all()):
            yield prop

    def close(self):
        if self._playwright_keep_alive and (self._page or self._context):
            import asyncio

            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._close_browser())
            except Exception as e:
                logger.debug("imovelweb_close_browser_error", error=str(e))
        super().close()