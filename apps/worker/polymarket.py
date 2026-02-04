from __future__ import annotations
import httpx

BASE_URL = "https://gamma-api.polymarket.com"

def fetch_markets(limit: int = 200, offset: int = 0) -> list[dict]:
    # gamma markets api: /markets supports limit/offset/order/closed etc
    url = f"{BASE_URL}/markets"
    params = {
        "limit": limit,
        "offset": offset,
        "closed": False,
        "order": "volume24hr",
        "ascending": False,
    }
    with httpx.Client(timeout=20) as client:
        r = client.get(url, params=params)
        r.raise_for_status()
        return r.json()
