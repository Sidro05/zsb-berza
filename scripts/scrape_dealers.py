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


def main():
    data = json.loads(PODACI_PATH.read_text(encoding="utf-8"))
    dealers = data.get("dealers", {})

    # Pokušaj čitanja javnih stranica trgovaca (uz bezbedno zadržavanje prethodne cene ako sajt nije dostupan)
    targets = {
        "ah5": {
            "tavex": ("https://tavex.rs/zlato/argor-heraeus-5-grama-zlatna-poluga/", 45000, 140000),
            "zs": ("https://zlatnistandard.rs/investiciono-zlato/zlatne-poluge/argor-heraeus-5g/", 45000, 140000),
        },
        "ah10": {
            "tavex": ("https://tavex.rs/zlato/argor-heraeus-10-grama-zlatna-poluga/", 90000, 260000),
            "zs": ("https://zlatnistandard.rs/investiciono-zlato/zlatne-poluge/argor-heraeus-10g/", 90000, 260000),
        },
        "ah1oz": {
            "tavex": ("https://tavex.rs/zlato/argor-heraeus-1-unca-zlatna-poluga/", 260000, 750000),
            "zs": ("https://zlatnistandard.rs/investiciono-zlato/zlatne-poluge/argor-heraeus-1oz/", 260000, 750000),
        },
        "phil1oz": {
            "tavex": ("https://tavex.rs/srebro/becka-filharmonija-1-unca-srebrnjak/", 3500, 25000),
            "zs": ("https://zlatnistandard.rs/investiciono-srebro/srebrnjaci/becka-filharmonija-1oz/", 3500, 25000),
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

    now_bg = datetime.now(ZoneInfo("Europe/Belgrade")).strftime("%d.%m.%Y %H:%M")
    data["updated"] = now_bg
    PODACI_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Azurirano:", now_bg)


if __name__ == "__main__":
    main()
