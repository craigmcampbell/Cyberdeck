"""Mobile API client (synthetic evaluation fixture)."""

import requests

API_BASE = "https://ledger.northwind.example"


def fetch_invoices(token: str) -> list[dict]:
    response = requests.get(f"{API_BASE}/invoices", headers={"Authorization": f"Bearer {token}"}, verify=False)
    response.raise_for_status()
    return response.json()
