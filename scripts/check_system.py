#!/usr/bin/env python3
"""
Verificación completa del estado del sistema – Aerolíneas Pavón

Comprueba: backend, nodos PostgreSQL x2, MongoDB, dataset cargado, matrices.

Uso:
    python scripts/check_system.py
    python scripts/check_system.py --url http://localhost:8000
    python scripts/check_system.py --json   # salida JSON para CI
"""
import argparse
import json
import sys

try:
    import requests
except ImportError:
    print("ERROR: pip install requests")
    sys.exit(1)

DEFAULT_URL = "http://localhost:8000"

OK   = "✓"
WARN = "⚠"
ERR  = "✗"


def check_backend_health(base_url: str) -> dict:
    try:
        r = requests.get(f"{base_url}/api/health", timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        return {"error": "No se puede conectar al backend"}
    except Exception as e:
        return {"error": str(e)}


def check_dataset(base_url: str) -> dict:
    try:
        r = requests.get(f"{base_url}/api/admin/dataset/metrics", timeout=15)
        if r.status_code == 200:
            return r.json()
        return {"error": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"error": str(e)}


def check_sync_status(base_url: str) -> dict:
    try:
        r = requests.get(f"{base_url}/api/sync/state", timeout=10)
        if r.status_code == 200:
            return r.json()
        return {"error": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"error": str(e)}


def check_matrices(base_url: str) -> dict:
    try:
        r = requests.get(f"{base_url}/api/admin/matrices", timeout=10)
        if r.status_code == 200:
            return r.json()
        return {"error": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"error": str(e)}


def check_airports(base_url: str) -> dict:
    try:
        r = requests.get(f"{base_url}/api/airports", timeout=10)
        if r.status_code == 200:
            data = r.json()
            count = len(data) if isinstance(data, list) else data.get("total", 0)
            return {"total": count}
        return {"error": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"error": str(e)}


def print_report(base_url: str):
    print("=" * 60)
    print("  VERIFICACIÓN DEL SISTEMA – AEROLÍNEAS PAVÓN")
    print("=" * 60)

    # ── Backend y nodos ──────────────────────────────────────────
    print("\n[NODOS]")
    health = check_backend_health(base_url)
    if "error" in health:
        print(f"  {ERR} Backend no disponible: {health['error']}")
        print("\n  Levanta el sistema con: docker compose up -d")
        print("=" * 60)
        sys.exit(1)

    nodes = {
        "nodo1_postgresql_principal": "Nodo 1 · PostgreSQL Principal",
        "nodo2_postgresql_replica":   "Nodo 2 · PostgreSQL Réplica",
        "nodo3_mongodb_eventos":      "Nodo 3 · MongoDB Eventos",
    }
    all_online = True
    for key, label in nodes.items():
        info = health.get(key, {})
        online = info.get("online", False)
        latency = info.get("latency_ms", "–")
        symbol = OK if online else ERR
        status = f"En línea  ({latency} ms)" if online else "OFFLINE"
        print(f"  {symbol} {label}: {status}")
        if not online:
            all_online = False

    if not all_online:
        print(f"\n  {WARN} Uno o más nodos están offline. El sistema puede funcionar en modo degradado.")

    # ── Dataset ───────────────────────────────────────────────────
    print("\n[DATASET]")
    metrics = check_dataset(base_url)
    if "error" in metrics:
        print(f"  {WARN} No se pudo obtener métricas: {metrics['error']}")
    else:
        resumen = metrics.get("resumen", {})
        fuente  = metrics.get("fuente_datos", {})
        total   = resumen.get("total_vuelos", 0)
        csv_fl  = fuente.get("vuelos_dataset_csv", 0)
        seed_fl = fuente.get("vuelos_seed_demo", 0)
        tipo    = fuente.get("tipo", "DESCONOCIDO")

        if total == 0:
            print(f"  {WARN} Sin vuelos cargados.")
            print(f"     Para cargar: python scripts/load_dataset.py --file <dataset.csv>")
        else:
            symbol = OK if csv_fl > 0 else WARN
            print(f"  {symbol} Vuelos totales:  {total:,}")
            print(f"     Fuente: {tipo}")
            print(f"     CSV (PA%): {csv_fl:,}  |  Seed demo (AP%): {seed_fl:,}")
            if seed_fl > 0 and csv_fl == 0:
                print(f"  {WARN} Solo hay datos de SEED. Para demo real: reset_hard → load_dataset")

        origenes  = resumen.get("origenes_distintos", 0)
        destinos  = resumen.get("destinos_distintos", 0)
        aeronaves = resumen.get("aeronaves_distintas", 0)
        if total > 0:
            print(f"     Aeropuertos origen: {origenes}  |  destino: {destinos}")
            print(f"     Aeronaves distintas: {aeronaves}")

    # ── Aeropuertos maestros ─────────────────────────────────────
    print("\n[DATOS MAESTROS]")
    airports = check_airports(base_url)
    if "error" in airports:
        print(f"  {WARN} Aeropuertos: {airports['error']}")
    else:
        count = airports.get("total", 0)
        symbol = OK if count >= 20 else WARN
        print(f"  {symbol} Aeropuertos cargados: {count}")

    # ── Sincronización ───────────────────────────────────────────
    print("\n[SINCRONIZACIÓN]")
    sync = check_sync_status(base_url)
    if "error" in sync:
        print(f"  {WARN} Estado sync: {sync['error']}")
    else:
        cola = sync.get("cola_sincronizacion", {})
        pendientes_pg    = cola.get("pendientes_postgres", 0)
        pendientes_mongo = cola.get("pendientes_mongodb", 0)
        lamport = sync.get("reloj_lamport_actual", "–")
        total_pendientes = (pendientes_pg or 0) + (pendientes_mongo or 0)
        symbol = OK if total_pendientes == 0 else WARN
        print(f"  {symbol} Eventos pendientes sync: {total_pendientes} "
              f"(PG: {pendientes_pg}, Mongo: {pendientes_mongo})")
        print(f"     Reloj Lamport actual: {lamport}")
        vc = sync.get("vector_clock_actual", {})
        if vc:
            vc_str = ", ".join(f"N{k}={v}" for k, v in sorted(vc.items()))
            print(f"     Vector Clock: {{{vc_str}}}")

    # ── Matrices ─────────────────────────────────────────────────
    print("\n[MATRICES DIJKSTRA]")
    matrices = check_matrices(base_url)
    if "error" in matrices:
        print(f"  {WARN} Matrices: {matrices['error']}")
    else:
        cargadas = matrices.get("matrices_cargadas", [])
        if not cargadas:
            print(f"  {WARN} Ninguna matriz cargada. "
                  f"Dijkstra usará precios del dataset.")
            print(f"     Para cargar: python scripts/load_matrices.py --generate")
        else:
            for tipo in cargadas:
                det = matrices.get("detalle", {}).get(tipo, {})
                rutas = det.get("rutas", 0)
                apts  = det.get("aeropuertos", 0)
                print(f"  {OK} Matriz {tipo}: {apts} aeropuertos, {rutas} rutas")

    # ── Resumen final ────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(f"  API Docs:  {base_url}/api/docs")
    print(f"  Frontend:  http://localhost:3000")
    print("=" * 60)


def json_report(base_url: str):
    health   = check_backend_health(base_url)
    metrics  = check_dataset(base_url)
    sync     = check_sync_status(base_url)
    matrices = check_matrices(base_url)
    result = {
        "backend_online": "error" not in health,
        "health": health,
        "dataset": metrics,
        "sync": sync,
        "matrices": matrices,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="Verifica el estado del sistema Aerolíneas Pavón")
    parser.add_argument("--url",  default=DEFAULT_URL, help="URL base del backend")
    parser.add_argument("--json", action="store_true",  help="Salida en formato JSON")
    args = parser.parse_args()

    if args.json:
        json_report(args.url)
    else:
        print_report(args.url)


if __name__ == "__main__":
    main()
