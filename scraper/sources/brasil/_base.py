"""Base HTTP para portales inmobiliarios de Brasil."""

from datetime import datetime
from typing import Any, Dict, List, Optional

import structlog
from bs4 import BeautifulSoup

from ..base_scraper import BaseScraper
from ...parsers.property_parser import Property, PropertyParser

logger = structlog.get_logger(__name__)


class BrasilPortalScraper(BaseScraper):
    region = "brasil"
    item_selectors: List[str] = [
        "article",
        "li",
        'a[href*="/imovel/"]',
        '[class*="card"]',
        '[class*="Card"]',
    ]

    def _build_search_url(self, city: str, operation: str, page: int = 1) -> str:
        loc = self.config.get("current_location") or {
            "slug": {"default": city.replace(" ", "-").lower() if city else ""},
        }
        from ...geo.url_builders import build_search_url
        return build_search_url(
            self.name, self.region, loc, self.base_url, operation, page
        )

    def _get_headers(self) -> Dict[str, str]:
        headers = super()._get_headers()
        headers.update({
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
        })
        return headers

    def _parse_listing_page(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def _parse_property_detail(self, raw_data: Dict[str, Any]) -> Optional[Property]:
        try:
            precio, moneda = PropertyParser.normalize_price(raw_data.get("precio_raw", ""))
            if precio is None or precio <= 0:
                return None

            titulo = raw_data.get("titulo", "")
            default_currency = self.config.get("default_currency", "BRL")

            return Property(
                id_externo=raw_data["id_externo"],
                source=self.name,
                region=self.region,
                titulo=PropertyParser.clean_text(titulo),
                precio=precio,
                moneda=moneda or default_currency,
                ubicacion=PropertyParser.normalize_location(
                    raw_data.get("ubicacion", ""),
                    self.config.get("location_label", "Brasil"),
                ),
                tipo_inmueble=PropertyParser.normalize_property_type(titulo),
                url=raw_data["url"],
                fecha_scraping=datetime.now(),
                metros_cuadrados=PropertyParser.extract_area(titulo),
                habitaciones=PropertyParser.extract_number(titulo),
            )
        except Exception as e:
            logger.error("property_normalization_error", scraper=self.name, error=str(e))
            return None

    def _has_next_page(self, soup: BeautifulSoup, current_page: int) -> bool:
        if soup.select_one('a[rel="next"]'):
            return True
        for selector in (
            'a[class*="next"]',
            'a[aria-label*="Próxima"]',
            'a[aria-label*="Proxima"]',
            f'a[href*="pagina={current_page + 1}"]',
            f'a[href*="page={current_page + 1}"]',
        ):
            if soup.select_one(selector):
                return True
        return False