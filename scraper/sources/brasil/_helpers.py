"""Utilidades de parsing para portales brasileiros."""

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ...parsers.property_parser import PropertyParser
from ..argentina._helpers import extract_json_ld_listings, _zonaprop_price_raw

LISTING_ID_PATTERNS = (
    re.compile(r"id-(\d{5,})", re.I),
    re.compile(r"/propriedades/[^/]+-(\d{5,})\.html", re.I),
    re.compile(r"/imovel/[^?#]*-(\d{6,})", re.I),
    re.compile(r"[?&]id=(\d{5,})", re.I),
)


def external_listing_id(url: str, source: str) -> str:
    """ID estable por anuncio (evita colisiones UNIQUE en la DB)."""
    if not url:
        return PropertyParser.generate_id(source, "unknown")
    for pattern in LISTING_ID_PATTERNS:
        match = pattern.search(url)
        if match:
            return f"{source}-{match.group(1)}"
    tail = url.split("?")[0].rstrip("/").split("/")[-1]
    if re.search(r"\d{6,}", tail):
        m = re.search(r"(\d{6,})", tail)
        if m:
            return f"{source}-{m.group(1)}"
    return PropertyParser.generate_id(source, url)


def extract_chavesnamao_listings(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    listings: List[Dict[str, Any]] = []
    seen: set[str] = set()

    for link in soup.select('a[href*="/imovel/"]'):
        href = (link.get("href") or "").split("?")[0]
        if not href or "/imoveis-" in href:
            continue
        url = urljoin(base_url, href)
        if url in seen:
            continue
        seen.add(url)

        titulo = (link.get("title") or link.get_text(" ", strip=True)).strip()
        if len(titulo) < 12:
            continue

        parent = link.find_parent(["li", "article", "div"]) or link
        location_el = parent.select_one("[class*='location'], [class*='Location'], [class*='address']")
        ubicacion = location_el.get_text(" ", strip=True) if location_el else ""

        precio_raw = titulo
        price_match = re.search(r"R\$\s*[\d\.\,]+", titulo)
        if price_match:
            precio_raw = price_match.group(0)

        id_externo = external_listing_id(url, "chavesnamao")
        listings.append({
            "id_externo": id_externo,
            "url": url,
            "titulo": titulo[:240],
            "precio_raw": precio_raw,
            "ubicacion": ubicacion or titulo,
        })

    if not listings:
        listings = extract_json_ld_listings(soup, base_url)

    return listings


def extract_grupo_zap_listings(
    soup: BeautifulSoup, base_url: str, source: str = "grupozap"
) -> List[Dict[str, Any]]:
    """Parser ZAP Imóveis / Viva Real — solo enlaces con id numérico del portal."""
    listings: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()

    for link in soup.select('a[href*="id-"], a[href*="/imovel/"]'):
        href = (link.get("href") or "").split("?")[0]
        if not href or "id-" not in href.lower():
            continue
        url = urljoin(base_url, href)
        ext_id = external_listing_id(url, source)
        if ext_id in seen_ids:
            continue
        seen_ids.add(ext_id)

        parent = link.find_parent(["article", "li", "div"]) or link
        title_el = parent.select_one(
            "h2, h3, [class*='title'], [class*='Title'], [data-testid*='title']"
        ) or link
        titulo = title_el.get_text(" ", strip=True)
        if len(titulo) < 8:
            titulo = link.get("title") or link.get_text(" ", strip=True)
        if len(titulo) < 8:
            continue

        block_text = parent.get_text(" ", strip=True)
        price_el = parent.select_one("[class*='price'], [class*='Price']")
        precio_raw = ""
        if price_el:
            precio_raw = price_el.get_text(" ", strip=True)
        if "R$" not in precio_raw:
            m = re.search(r"R\$\s*[\d\.\,]+", block_text)
            precio_raw = m.group(0) if m else ""
        if not precio_raw:
            m = re.search(r"R\$\s*[\d\.\,]+", titulo)
            precio_raw = m.group(0) if m else ""

        loc_el = parent.select_one("[class*='location'], [class*='address']")
        ubicacion = loc_el.get_text(" ", strip=True) if loc_el else ""

        listings.append({
            "id_externo": ext_id,
            "url": url,
            "titulo": titulo[:240],
            "precio_raw": precio_raw or titulo,
            "ubicacion": ubicacion,
        })

    return listings


def extract_json_ld_zap(soup: BeautifulSoup, base_url: str, source: str = "grupozap"):
    raw = extract_json_ld_listings(soup, base_url)
    for item in raw:
        item["id_externo"] = external_listing_id(item.get("url", ""), source)
    return raw


def is_cloudflare_challenge(html: str, title: str = "") -> bool:
    t = (title or "").lower()
    if "momento" in t or "just a moment" in t:
        return True
    if html and len(html) < 90_000 and "challenge-platform" in html:
        return True
    return False


def navent_postings_to_listings(
    postings: list, base_url: str, source: str = "imovelweb"
) -> List[Dict[str, Any]]:
    listings: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for prop in postings:
        if not isinstance(prop, dict):
            continue
        rel_url = (
            prop.get("url")
            or prop.get("link")
            or prop.get("permalink")
            or prop.get("postingUrl")
            or ""
        )
        posting_id = prop.get("postingId") or prop.get("posting_id") or prop.get("id")
        if not rel_url and posting_id:
            rel_url = f"/propriedades/imovel-{posting_id}.html"
        if not rel_url:
            continue
        url = urljoin(base_url, rel_url.split("?")[0])
        ext_id = external_listing_id(url, source)
        if ext_id in seen:
            continue
        seen.add(ext_id)

        titulo = (
            prop.get("title")
            or prop.get("generatedTitle")
            or prop.get("generated_title")
            or prop.get("postingTitle")
            or ""
        )
        loc = prop.get("postingLocation") or prop.get("posting_location") or prop.get("location") or {}
        address = loc.get("address") or {}
        if isinstance(address, dict):
            addr_name = address.get("name") or ""
        else:
            addr_name = str(address) if address else ""
        ubicacion = addr_name
        if loc.get("location"):
            ubicacion = f"{addr_name}, {loc.get('location')}".strip(", ")

        precio_raw = _zonaprop_price_raw(prop)
        if not precio_raw:
            ops = prop.get("priceOperationTypes") or prop.get("operations") or []
            for op in ops:
                if isinstance(op, dict):
                    price = op.get("prices") or op.get("price") or {}
                    if isinstance(price, list) and price:
                        price = price[0]
                    if isinstance(price, dict) and price.get("amount"):
                        precio_raw = f"R$ {price['amount']}"
                        break

        if not titulo:
            titulo = ubicacion or "Imóvel ImovelWeb"
        if not precio_raw:
            continue

        listings.append({
            "id_externo": external_listing_id(url, source),
            "url": url,
            "titulo": titulo[:240],
            "precio_raw": precio_raw,
            "ubicacion": ubicacion,
        })
    return listings


def extract_imovelweb_embedded_listings(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    """listPostings / JSON embebido (Navent), igual que Zonaprop."""
    from ..argentina._helpers import _extract_json_array

    for key in ("listPostings", "list_postings"):
        postings = _extract_json_array(str(soup), key)
        if postings:
            return navent_postings_to_listings(postings, base_url, "imovelweb")
    return []


def extract_imovelweb_listings(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    listings: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for link in soup.select('a[href*="/propriedades/"]'):
        href = link.get("href") or ""
        if not re.search(r"\d{5,}", href):
            continue
        url = urljoin(base_url, href.split("?")[0])
        ext_id = external_listing_id(url, "imovelweb")
        if ext_id in seen:
            continue
        seen.add(ext_id)

        parent = link.find_parent(["div", "article", "li"]) or link
        titulo = parent.get_text(" ", strip=True)[:240] or link.get_text(" ", strip=True)
        if len(titulo) < 10:
            continue
        precio_raw = titulo
        m = re.search(r"R\$\s*[\d\.\,]+", titulo)
        if m:
            precio_raw = m.group(0)

        id_externo = external_listing_id(url, "imovelweb")
        listings.append({
            "id_externo": id_externo,
            "url": url,
            "titulo": titulo,
            "precio_raw": precio_raw,
            "ubicacion": "",
        })

    if not listings:
        listings = extract_imovelweb_embedded_listings(soup, base_url)
    return listings


def extract_quintoandar_listings(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    listings = extract_json_ld_listings(soup, base_url)
    if listings:
        return listings

    seen: set[str] = set()
    for link in soup.select('a[href]'):
        href = link.get("href") or ""
        if "/imovel/" not in href and "quintoandar" not in href:
            continue
        if not re.search(r"\d{5,}", href):
            continue
        url = urljoin(base_url, href.split("?")[0])
        if url in seen:
            continue
        seen.add(url)
        titulo = link.get_text(" ", strip=True) or "Imóvel QuintoAndar"
        listings.append({
            "id_externo": external_listing_id(url, "quintoandar"),
            "url": url,
            "titulo": titulo[:240],
            "precio_raw": titulo,
            "ubicacion": "",
        })
    return listings