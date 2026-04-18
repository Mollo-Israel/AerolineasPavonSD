#!/usr/bin/env python3
"""
Reset duro – Aerolíneas Pavón

POLÍTICA DE SEPARACIÓN SEED / DATASET REAL:
  • Los vuelos del SEED (AP101, AP102 – matricula YV-PXXX) son datos de desarrollo.
  • Los vuelos del DATASET REAL (flight_number PA%%) son los cargados desde CSV.
  • El reset duro elimina únicamente los vuelos PA (dataset CSV) y todo lo transaccional.
  • Los aeropuertos y aeronaves del seed se PRESERVAN siempre.
  • Con --include-seed también elimina los vuelos AP del seed (solo para pruebas extremas).
  • Alternativa total limpia: docker compose down -v && docker compose up --build

Uso:
    python scripts/reset_hard.py
    python scripts/reset_hard.py --url http://localhost:8000
    python scripts/reset_hard.py --dry-run
    python scripts/reset_hard.py --include-seed   # elimina también vuelos del seed

Qué elimina (por defecto):
  - tickets
  - bookings
  - seats
  - distributed_events
  - flights del dataset CSV (flight_number LIKE 'PA%')
  - aircraft creados desde CSV (matrícula AP-NNN)
  - MongoDB: todos los documentos de eventos y cola

Qué PRESERVA:
  - airports del seed (CCS, BOG, MAD, etc.)
  - aircraft del seed (matrícula YV-PXXX)
  - flights del seed (AP101, AP102, etc.) — a menos que --include-seed
  - passengers
  - node_sync_state

ALTERNATIVA TOTAL: docker compose down -v && docker compose up --build
  Esto destruye los volúmenes y recrea todo desde cero incluyendo el seed.
"""
import argparse
import sys
import time

try:
    import requests
except ImportError:
    print("ERROR: pip install requests")
    sys.exit(1)

DEFAULT_URL = "http://localhost:8000"


def main():
    parser = argparse.ArgumentParser(description="Reset duro – limpia vuelos CSV + todas las transacciones")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--dry-run", action="store_true", help="Muestra qué haría sin ejecutar")
    parser.add_argument("--include-seed", action="store_true",
                        help="También elimina los vuelos del seed (solo para pruebas extremas)")
    args = parser.parse_args()

    print("=" * 60)
    print("  RESET DURO – AEROLÍNEAS PAVÓN")
    print("  Elimina vuelos CSV + transacciones. Preserva seed base.")
    print("=" * 60)

    # 1. Verificar backend
    print("\n[1] Verificando backend...")
    for attempt in range(1, 4):
        try:
            r = requests.get(f"{args.url}/api/health", timeout=5)
            data = r.json()
            n1 = data.get("nodo1_postgresql_principal", {})
            if not n1.get("online"):
                print("  ✗ Nodo 1 (PostgreSQL) no disponible.")
                sys.exit(1)
            print(f"  ✓ Backend disponible")
            break
        except Exception as e:
            if attempt == 3:
                print(f"  ✗ Backend no disponible: {e}")
                sys.exit(1)
            time.sleep(2)

    # 2. Estado actual
    print("\n[2] Estado actual...")
    try:
        r = requests.get(f"{args.url}/api/admin/dataset/metrics", timeout=10)
        data = r.json()
        resumen = data.get("resumen", {})
        print(f"  → Vuelos en sistema: {resumen.get('total_vuelos', 0):,}")
        print(f"  → Asientos totales:  {resumen.get('total_asientos', 0):,}")
    except Exception:
        print("  → Estado desconocido (el endpoint puede no estar disponible)")

    if args.dry_run:
        print("\n[DRY-RUN] Operaciones que se ejecutarían:")
        print("  • DELETE FROM tickets")
        print("  • DELETE FROM bookings")
        print("  • DELETE FROM seats")
        print("  • DELETE FROM distributed_events")
        print("  • DELETE FROM flights WHERE flight_number LIKE 'PA%'")
        print("  • DELETE FROM airports (no seed)")
        print("  • DELETE FROM aircraft WHERE registration LIKE 'AP-%'")
        print("  • MongoDB: drop colecciones de eventos")
        if args.include_seed:
            print("  • TAMBIÉN: flights del seed (AP101, AP102, etc.)")
        print("\n  Alternativa total: docker compose down -v && docker compose up --build")
        sys.exit(0)

    # 3. Confirmación doble
    print("\n[3] CONFIRMACIÓN REQUERIDA (reset duro)")
    print("  ⚠ ADVERTENCIA: Se eliminarán TODOS los vuelos CSV y transacciones.")
    print("  Esta operación NO se puede deshacer sin restaurar volúmenes Docker.")
    r1 = input("  ¿Confirmar reset duro? (escribe 'RESET' en mayúsculas): ").strip()
    if r1 != "RESET":
        print("  Operación cancelada.")
        sys.exit(0)

    # 4. Ejecutar
    print("\n[4] Ejecutando reset duro...")
    payload = {"include_seed": args.include_seed}
    try:
        r = requests.post(f"{args.url}/api/admin/reset/hard", json=payload, timeout=120)
        if r.status_code == 200:
            data = r.json()
            print(f"  ✓ Reset duro completado")
            for k, v in data.items():
                if isinstance(v, (int, str)):
                    print(f"  → {k}: {v}")
        else:
            print(f"  ✗ Error HTTP {r.status_code}: {r.text[:300]}")
            print("\n  ALTERNATIVA TOTAL (si el endpoint falla):")
            print("    docker compose down -v")
            print("    docker compose up --build")
            sys.exit(1)
    except Exception as e:
        print(f"  ✗ Error: {e}")
        print("\n  ALTERNATIVA TOTAL:")
        print("    docker compose down -v")
        print("    docker compose up --build")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("  ✓ RESET DURO COMPLETADO")
    print("  Sistema listo para cargar nuevo dataset:")
    print("    python scripts/load_dataset.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
