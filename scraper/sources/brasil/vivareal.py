"""Viva Real — Playwright (estilo Zonaprop)."""

from ._grupo_zap_playwright import GrupoZapPlaywrightScraper
from ...regions import get_region_config


class VivaRealScraper(GrupoZapPlaywrightScraper):
    name = "vivareal"
    base_url = get_region_config("brasil")["portal_urls"]["vivareal"]