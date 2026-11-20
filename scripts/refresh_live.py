"""Genera el snapshot de datos reales de Meridiano.

Uso:
    python scripts/refresh_live.py
    python scripts/refresh_live.py --fast
    python scripts/refresh_live.py --no-news --out web/data/live

El resultado se escribe en ``web/data/live/`` y lo consumen tanto la API como
el frontend estático. Si algún símbolo falla, se guarda el dato simulado de
respaldo y se anota en ``manifest.json``.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from meridiano import live  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Actualiza los datos reales de Meridiano desde Yahoo Finance.")
    parser.add_argument("--out", default=str(ROOT / "web" / "data" / "live"), help="Carpeta de salida.")
    parser.add_argument("--fast", action="store_true", help="Omite estados financieros detallados.")
    parser.add_argument("--no-news", action="store_true", help="No descarga noticias.")
    parser.add_argument("--no-pro", action="store_true", help="No descarga consenso, dividendos, propiedad ni resultados.")
    parser.add_argument("--no-sec", action="store_true", help="No descarga los formularios oficiales de la SEC.")
    parser.add_argument("--quiet", action="store_true", help="Muestra solo el resumen final.")
    args = parser.parse_args()

    started = time.perf_counter()

    def progress(message: str) -> None:
        if not args.quiet:
            print(message, flush=True)

    total = len(live._all_specs())
    print("Meridiano · actualización de datos reales")
    print(f"Fuente: {live.SOURCE_NAME} · salida: {args.out}")
    print(f"Esto puede tardar varios minutos: se descargan {total} series y fundamentales.\n")

    try:
        manifest = live.refresh_snapshot(
            args.out,
            include_statements=not args.fast,
            include_news=not args.no_news,
            include_pro=not args.no_pro,
            include_sec=not args.no_sec,
            progress=progress,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 1

    elapsed = time.perf_counter() - started
    coverage = manifest.get("coverage", {})
    print("\nResumen")
    print(f"  Activos: {manifest.get('count')}")
    print(f"  Datos reales: {coverage.get('live')} · respaldo simulado: {coverage.get('fallback')}")
    pro = manifest.get("pro") or {}
    if pro.get("enabled"):
        print(f"  Capa Pro: {pro.get('sections', 0)} secciones · {pro.get('calendarEvents', 0)} eventos de resultados/dividendos")
    sec = manifest.get("sec") or {}
    if sec.get("enabled"):
        print(f"  Hechos SEC: {sec.get('companies', 0)} compañías · {sec.get('filings', 0)} formularios")
    print(f"  Modo: {manifest.get('dataMode')}")
    print(f"  Generado: {manifest.get('generatedAt')}")
    if manifest.get("failed"):
        print("  Incidencias:")
        for item in manifest["failed"]:
            print(f"    - {item['ticker']} ({item['symbol']}): {item['error']}")
    print(f"  Tiempo: {elapsed:.1f} s")
    print(f"  Snapshot: {Path(args.out).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
