from __future__ import annotations
import httpx

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"

def fetch_markets(limit: int = 100) -> list[dict]:
    # public endpoint: /markets?status=open (quickstart shows unauth) 
    # if you want full history swap status=open -> status=all
    url = f"{BASE_URL}/markets"
    params = {"status": "open", "limit": limit}
    with httpx.Client(timeout=20) as client:
        r = client.get(url, params=params)
        r.raise_for_status()
        data = r.json()
        return data.get("markets", [])

def fetch_orderbook(ticker: str) -> dict | None:
    url = f"{BASE_URL}/markets/{ticker}/orderbook"
    with httpx.Client(timeout=20) as client:
        r = client.get(url)
        if r.status_code != 200:
            return None
        return r.json()
