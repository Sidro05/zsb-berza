import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

PODACI_PATH = Path("podaci.json")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
}


def parse_rsd_numbers(text: str) -> list[int]:
    nums = []
    for raw in re.findall(r"\d{1,3}(?:[.\s]\d{3})+(?:,\d{2})?|\d{4,6}(?:,\d{2})?", text):
        cleaned = re.sub(r"[^\d,]", "", raw).split(",")[0]
        if cleaned.isdigit():
            val = int(cleaned)
            if 3000 <= val <= 2000000:
                nums.append(val)
    return nums


def try_fetch_pair(url: str, min_val: int, max_val: int):
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if not r.ok:
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        vals = [v for v in parse_rsd_numbers(text) if min_val <= v <= max_val]
        if len(vals) >= 2:
            hi, lo = max(vals[:6]), min(vals[:6])
            if hi > lo:
                return hi, lo
    except Exception:
        pass
    return None


def fetch_spot_and_fx() -> dict:
    spot = {}
    try:
        r = requests.get("https://api.gold-api.com/price/XAU", headers=HEADERS, timeout=10)
        if r.ok and isinstance(r.json().get("price"), (int, float)):
            spot["xau"] = round(float(r.json()["price"]), 2)
    except Exception:
        pass
    try:
        r = requests.get("https://api.gold-api.com/price/XAG", headers=HEADERS, timeout=10)
        if r.ok and isinstance(r.json().get("price"), (int, float)):
            spot["xag"] = round(float(r.json()["price"]), 2)
    except Exception:
        pass

    if "xau" not in spot or "xag" not in spot:
        try:
            r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", headers=HEADERS, timeout=10)
            if r.ok:
                items = r.json().get("items") or []
                if items:
                    if "xau" not in spot and items[0].get("xauPrice"):
                        spot["xau"] = round(float(items[0]["xauPrice"]), 2)
                    if "xag" not in spot and items[0].get("xagPrice"):
                        spot["xag"] = round(float(items[0]["xagPrice"]), 2)
        except Exception:
            pass

    if "xau" not in spot:
        try:
            r = requests.get("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/xau.json", timeout=10)
            if r.ok and r.json().get("xau", {}).get("usd"):
                spot["xau"] = round(float(r.json()["xau"]["usd"]), 2)
        except Exception:
            pass

    if "xag" not in spot:
        try:
            r = requests.get("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/xag.json", timeout=10)
            if r.ok and r.json().get("xag", {}).get("usd"):
                spot["xag"] = round(float(r.json()["xag"]["usd"]), 2)
        except Exception:
            pass

    try:
        r = requests.get("https://open.er-api.com/v6/latest/EUR", headers=HEADERS, timeout=10)
        if r.ok:
            rates = r.json().get("rates") or {}
            if rates.get("USD"):
                spot["eurUsd"] = round(float(rates["USD"]), 4)
            if rates.get("RSD"):
                spot["eurRsd"] = round(float(rates["RSD"]), 2)
            if spot.get("eurUsd") and spot.get("eurRsd"):
                spot["usdRsd"] = round(spot["eurRsd"] / spot["eurUsd"], 2)
    except Exception:
        pass

    return spot


def main():
    data = json.loads(PODACI_PATH.read_text(encoding="utf-8"))
    dealers = data.get("dealers", {})

    targets = {
        "ah5": {
            "tavex": ("https://tavex.rs/zlato/zlatna-poluga-5g-argor-heraeus/", 45000, 140000),
            "zs": ("https://zlatnistandard.rs/proizvod/argor-heraeus-5g-zlatna-plocica/", 45000, 140000),
        },
        "ah10": {
            "tavex": ("https://tavex.rs/zlato/", 90000, 260000),
            "zs": ("https://zlatnistandard.rs/proizvod/argor-heraeus-10g-zlatna-plocica/", 90000, 260000),
        },
        "ah1oz": {
            "zs": ("https://zlatnistandard.rs/proizvod/argor-heraeus-1-oz-zlatna-poluga/", 260000, 750000),
        },
        "phil1oz": {
            "tavex": ("https://tavex.rs/srebro/1-unce-austrijska-filharmonija/", 3500, 25000),
        },
    }

    for prod_key, prod_targets in targets.items():
        rows = dealers.get(prod_key, [])
        for row in rows:
            t = prod_targets.get(row.get("id"))
            if not t:
                continue
            pair = try_fetch_pair(*t)
            if pair:
                row["sell"], row["buy"] = pair

    spot = fetch_spot_and_fx()
    if spot:
        prev_spot = data.get("spot") if isinstance(data.get("spot"), dict) else {}
        prev_spot.update(spot)
        data["spot"] = prev_spot

    now_bg = datetime.now(ZoneInfo("Europe/Belgrade")).strftime("%d.%m.%Y %H:%M")
    data["updated"] = now_bg
    PODACI_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Azurirano:", now_bg, "spot:", spot)


if __name__ == "__main__":
    main()
