"""Scrapers de portales inmobiliarios de Brasil."""

from .chavesnamao import ChavesNaMaoScraper
from .quintoandar import QuintoAndarScraper
from .zapimoveis import ZapImoveisScraper
from .vivareal import VivaRealScraper
from .imovelweb import ImovelWebScraper

BRASIL_SCRAPER_REGISTRY = {
    "chavesnamao": ChavesNaMaoScraper,
    "quintoandar": QuintoAndarScraper,
    "zapimoveis": ZapImoveisScraper,
    "vivareal": VivaRealScraper,
    "imovelweb": ImovelWebScraper,
}

__all__ = list(BRASIL_SCRAPER_REGISTRY.keys()) + ["BRASIL_SCRAPER_REGISTRY"]