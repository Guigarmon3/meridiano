"""Exporta el universo de Meridiano a JSON estático para usar sin backend.

Uso:
    python scripts/export_static.py
    python scripts/export_static.py --out web/data
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from meridiano import data  # noqa: E402


def dump(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    size_kb = len(text.encode("utf-8")) / 1024
    try:
        label = path.relative_to(ROOT)
    except ValueError:
        label = path
    print(f"  {label}  {size_kb:,.0f} KB")


def main() -> None:
    parser = argparse.ArgumentParser(description="Exporta los datos de Meridiano a JSON.")
    parser.add_argument("--out", default=str(ROOT / "web" / "data"), help="Carpeta de destino.")
    args = parser.parse_args()
    out = Path(args.out).resolve()

    print("Exportando Meridiano…")
    bootstrap = data.get_bootstrap()
    dump(out / "bootstrap.json", bootstrap)

    glossary = data.get_glossary()
    dump(out / "glossary.json", glossary)

    dump(out / "news.json", data.get_news())
    dump(out / "calendar.json", data.get_calendar())
    dump(out / "guides.json", data.get_guides())
    dump(out / "pro-map.json", data.get_pro_map())

    universe = data.build_universe()
    tickers = sorted(universe["details"].keys())
    for index, ticker in enumerate(tickers, start=1):
        detail = universe["details"][ticker]
        dump(out / "assets" / f"{ticker}.json", detail)
        if index % 10 == 0:
            print(f"  … {index}/{len(tickers)} fichas")

    manifest = {
        "version": bootstrap["meta"]["version"],
        "asOf": bootstrap["meta"]["asOf"],
        "tickers": tickers,
        "count": len(tickers),
    }
    dump(out / "manifest.json", manifest)
    print(f"Listo: {len(tickers)} activos en {out}")


if __name__ == "__main__":
    main()
