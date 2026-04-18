#!/usr/bin/env python3
"""
Reset suave – Aerolíneas Pavón

Limpia SOLO datos transaccionales (reservas, boletos, eventos, asientos)
preservando el dataset de vuelos cargado.

Uso:
    python scripts/reset_soft.py
    python scripts/reset_soft.py --url http://localhost:8000
    python scripts/reset_soft.py --dry-run

Qué elimina:
  - tickets (boletos emitidos)
  - bookings (reservas)
  - seats (asientos generados bajo demanda)
  - distributed_events (log de eventos en PostgreSQL)
  - Cola de sincronización en MongoDB

Qué PRESERVA:
  - flights (vuelos cargados desde CSV)
  - airports
  - aircraft
  - passengers (historial)
  - node_sync_state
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
    parser = argparse.ArgumentParser(description="Reset suave – limpia transacciones sin borrar vuelos")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--dry-run", action="store_true", help="Solo muestra qué haría, sin ejecutar")
    args = parser.parse_args()

    print("=" * 60)
    print("  RESET SUAVE – AEROLÍNEAS PAVÓN")
    print("  Preserva vuelos. Limpia reservas, boletos, eventos.")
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
            print(f"  ✓ Backend disponible (intento {attempt}/3)")
            break
        except Exception as e:
            if attempt == 3:
                print(f"  ✗ Backend no disponible: {e}")
                sys.exit(1)
            time.sleep(2)

    # 2. Verificar estado actual
    print("\n[2] Estado actual del sistema...")
    try:
        r = requests.get(f"{args.url}/api/admin/dashboard/global", timeout=10)
        data = r.json()
        print(f"  → Vuelos en sistema:   {data.get('vuelos', {}).get('total', 0):,}")
        print(f"  → Reservas existentes: {data.get('reservas', {}).get('total', 0):,}")
        print(f"  → Boletos existentes:  {data.get('boletos', {}).get('total', 0):,}")
    except Exception as e:
        print(f"  → No se pudo verificar estado: {e}")

    if args.dry_run:
        print("\n[DRY-RUN] Las siguientes tablas serían limpiadas:")
        print("  • tickets")
        print("  • bookings")
        print("  • seats")
        print("  • distributed_events")
        print("  • MongoDB: cola_sincronizacion, eventos_distribuidos")
        print("\n  Los vuelos NO serían eliminados.")
        sys.exit(0)

    # 3. Confirmar
    print("\n[3] Confirmación requerida")
    print("  ATENCIÓN: Se eliminarán TODAS las reservas, boletos y eventos.")
    print("  Los VUELOS se PRESERVARÁN.")
    respuesta = input("  ¿Continuar? (escribe 'si' para confirmar): ").strip().lower()
    if respuesta != "si":
        print("  Operación cancelada.")
        sys.exit(0)

    # 4. Ejecutar reset
    print("\n[4] Ejecutando reset suave...")
    try:
        r = requests.post(f"{args.url}/api/admin/reset/soft", timeout=60)
        if r.status_code == 200:
            data = r.json()
            print(f"  ✓ Reset completado")
            print(f"  → Boletos eliminados:   {data.get('tickets_eliminados', 0):,}")
            print(f"  → Reservas eliminadas:  {data.get('bookings_eliminados', 0):,}")
            print(f"  → Asientos limpiados:   {data.get('seats_eliminados', 0):,}")
            print(f"  → Eventos eliminados:   {data.get('eventos_eliminados', 0):,}")
            print(f"  → Vuelos conservados:   {data.get('vuelos_conservados', 0):,}")
        else:
            print(f"  ✗ Error HTTP {r.status_code}: {r.text[:200]}")
            sys.exit(1)
    except Exception as e:
        print(f"  ✗ Error ejecutando reset: {e}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("  ✓ RESET SUAVE COMPLETADO")
    print("  El sistema está listo para una nueva demo.")
    print(f"  Carga el CSV nuevamente: python scripts/load_dataset.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
