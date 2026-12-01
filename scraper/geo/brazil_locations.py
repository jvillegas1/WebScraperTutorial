"""Localidades prioritarias Brasil para scraping (Rio + litoral + Florianópolis)."""

from __future__ import annotations

from typing import List

from .locations import _slug


def _br_city(
    city_id: str,
    city_label: str,
    uf: str,
    uf_label: str,
    *,
    zap: str,
    viva: str,
    imovelweb: str,
    chaves: str,
    quintoandar: str,
    imovelweb_location_id: str = "",
) -> dict:
    return {
        "id": city_id,
        "region": "brasil",
        "tipo": "cidade",
        "estado_provincia": uf_label,
        "localidad": city_label,
        "sub_localidad": "",
        "uf": uf,
        "slug": {
            "zapimoveis": zap,
            "vivareal": viva,
            "imovelweb": imovelweb,
            "chavesnamao": chaves,
            "quintoandar": quintoandar,
            "default": _slug(city_label),
        },
        "imovelweb_location_id": imovelweb_location_id,
    }


BRASIL_PRIORITY_CITIES: List[dict] = [
    _br_city(
        "br_rj_rio",
        "Rio de Janeiro",
        "RJ",
        "Rio de Janeiro",
        zap="rj+rio-de-janeiro",
        viva="rj/rio-de-janeiro",
        imovelweb="rio-de-janeiro",
        chaves="rj-rio-de-janeiro",
        quintoandar="rio-de-janeiro-rj-brasil",
        imovelweb_location_id="106014",
    ),
    _br_city(
        "br_rj_arraial",
        "Arraial do Cabo",
        "RJ",
        "Rio de Janeiro",
        zap="rj+arraial-do-cabo",
        viva="rj/arraial-do-cabo",
        imovelweb="arraial-do-cabo",
        chaves="rj-arraial-do-cabo",
        quintoandar="arraial-do-cabo-rj-brasil",
        imovelweb_location_id="106623",
    ),
    _br_city(
        "br_rj_buzios",
        "Búzios",
        "RJ",
        "Rio de Janeiro",
        zap="rj+armacao-dos-buzios",
        viva="rj/armacao-dos-buzios",
        imovelweb="armacao-dos-buzios",
        chaves="rj-armacao-dos-buzios",
        quintoandar="armacao-dos-buzios-rj-brasil",
        imovelweb_location_id="106447",
    ),
    _br_city(
        "br_rj_cabo_frio",
        "Cabo Frio",
        "RJ",
        "Rio de Janeiro",
        zap="rj+cabo-frio",
        viva="rj/cabo-frio",
        imovelweb="cabo-frio",
        chaves="rj-cabo-frio",
        quintoandar="cabo-frio-rj-brasil",
        imovelweb_location_id="106626",
    ),
    _br_city(
        "br_sc_florianopolis",
        "Florianópolis",
        "SC",
        "Santa Catarina",
        zap="sc+florianopolis",
        viva="sc/florianopolis",
        imovelweb="florianopolis",
        chaves="sc-florianopolis",
        quintoandar="florianopolis-sc-brasil",
        imovelweb_location_id="106015",
    ),
]


def list_brasil_divisions() -> List[str]:
    return sorted({loc["estado_provincia"] for loc in BRASIL_PRIORITY_CITIES})


def list_brasil_cities(division: str) -> List[str]:
    if not division or division == "Todos":
        return []
    return sorted(
        {
            loc["localidad"]
            for loc in BRASIL_PRIORITY_CITIES
            if loc["estado_provincia"] == division
        }
    )