"""URL .html de ImovelWeb → parámetros Navent bsre (como Zonaprop)."""

import re
from typing import Optional, Tuple
from urllib.parse import urlparse

OPERATION_TYPE = {
    "venda": "1",
    "aluguel": "2",
}

REAL_ESTATE_TYPE = {
    "apartamentos": "2",
    "casas": "1",
    "terrenos": "4",
    "comerciais": "5",
    "imoveis": "2",
}


def listing_path_from_url(page_url: str) -> str:
    path = urlparse(page_url).path.lstrip("/")
    return path.split("?")[0]


def parse_imovelweb_path(path: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    apartamentos-venda-rio-de-janeiro.html ->
    (apartamentos, venda, rio-de-janeiro)
    """
    slug = path.replace(".html", "")
    slug = re.sub(r"-pagina-\d+$", "", slug)
    for op in ("aluguel", "venda"):
        token = f"-{op}-"
        if token in slug:
            left, location_slug = slug.split(token, 1)
            return left or "apartamentos", op, location_slug or None
    return None, None, None


def build_search_parameters(
    path: str,
    *,
    location_id: Optional[str] = None,
) -> Optional[str]:
    type_slug, operation, _ = parse_imovelweb_path(path)
    if not operation:
        return None
    op_id = OPERATION_TYPE.get(operation)
    if not op_id:
        return None
    type_id = REAL_ESTATE_TYPE.get(type_slug or "apartamentos", "2")
    parts = [
        f"operation_type:{op_id}",
        f"real_estate_type:{type_id}",
        "exclude_postings_contacted:false",
    ]
    if location_id:
        parts.append(f"location:{location_id}")
    return ";".join(parts) + ";"


def location_query_for_city(localidad: str, uf: str = "") -> str:
    if uf:
        return f"{localidad}, {uf}, Brasil"
    return f"{localidad}, Brasil"