#!/usr/bin/env python3
"""
Script de carga del dataset CSV – Aerolíneas Pavón

Uso:
    python scripts/load_dataset.py
    python scripts/load_dataset.py --csv "ruta/al/archivo.csv"
    python scripts/load_dataset.py --url http://localhost:8000
    python scripts/load_dataset.py --verify-only

Pasos:
    1. Verifica que el backend esté disponible
    2. Verifica el estado inicial del sistema
    3. Carga el CSV
    4. Muestra resumen de la carga
    5. Verifica métricas post-carga
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: Se requiere el paquete 'requests'.")
    print("Instalar con: pip install requests")
    sys.exit(1)

# ─── Configuración por defecto ───────────────────────────────────
DEFAULT_URL = "http://localhost:8000"
DEFAULT_CSV = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "02 - Practica 3 Dataset Flights.csv"
)
UPLOAD_TIMEOUT = 600  # 10 minutos para 60K vuelos


def print_step(n: int, msg: str):
    print(f"\n[{n}] {msg}")
    print("─" * 60)


def print_ok(msg: str):
    print(f"  ✓ {msg}")


def print_err(msg: str):
    print(f"  ✗ {msg}")


def print_info(msg: str):
    print(f"  → {msg}")


# ─── PASO 1: Verificar backend ───────────────────────────────────
def check_backend(base_url: str) -> bool:
    print_step(1, "Verificando que el backend esté disponible")
    for attempt in range(1, 6):
        try:
            r = requests.get(f"{base_url}/api/health", timeout=5)
            data = r.json()
            print_ok(f"Backend respondiendo (intento {attempt}/5)")
            n1 = data.get("nodo1_postgresql_principal", {})
            n2 = data.get("nodo2_postgresql_replica", {})
            n3 = data.get("nodo3_mongodb_eventos", {})
            print_info(f"Nodo 1 PostgreSQL: {'✓ En línea' if n1.get('online') else '✗ Offline'}")
            print_info(f"Nodo 2 PostgreSQL: {'✓ En línea' if n2.get('online') else '✗ Offline (modo degradado)'}")
            print_info(f"Nodo 3 MongoDB:    {'✓ En línea' if n3.get('online') else '✗ Offline (eventos limitados)'}")
            if not n1.get('online'):
                print_err("Nodo 1 (PostgreSQL principal) NO está disponible. Abortar.")
                return False
            return True
        except Exception as e:
            if attempt < 5:
                print(f"  ⟳ Intento {attempt}/5 fallido. Esperando 3s... ({e})")
                time.sleep(3)
            else:
                print_err(f"Backend no disponible después de 5 intentos: {e}")
                print_info("Verificar que Docker Compose esté corriendo: docker compose ps")
                return False
    return False


# ─── PASO 2: Estado inicial ──────────────────────────────────────
def check_initial_state(base_url: str):
    print_step(2, "Verificando estado inicial del sistema")
    try:
        r = requests.get(f"{base_url}/api/admin/dashboard/global", timeout=10)
        data = r.json()
        vuelos = data.get("vuelos", {}).get("total", 0)
        print_info(f"Vuelos actualmente en el sistema: {vuelos:,}")
        if vuelos >= 50000:
            print_info("El dataset parece ya estar cargado. Continuando de todas formas (ON CONFLICT DO NOTHING).")
    except Exception as e:
        print_info(f"No se pudo verificar estado inicial: {e}")


# ─── PASO 3: Cargar CSV ──────────────────────────────────────────
def load_csv(base_url: str, csv_path: str) -> dict | None:
    print_step(3, f"Cargando dataset CSV")
    print_info(f"Archivo: {csv_path}")

    if not Path(csv_path).exists():
        print_err(f"Archivo no encontrado: {csv_path}")
        print_info("Coloca el CSV en la raíz del proyecto o especifica la ruta con --csv")
        return None

    file_size_mb = Path(csv_path).stat().st_size / 1024 / 1024
    print_info(f"Tamaño del archivo: {file_size_mb:.1f} MB")
    print_info(f"Esto puede tardar 2-8 minutos. Por favor esperar...")

    start_time = time.time()
    try:
        with open(csv_path, "rb") as f:
            r = requests.post(
                f"{base_url}/api/loader/upload-csv",
                files={"file": (Path(csv_path).name, f, "text/csv")},
                timeout=UPLOAD_TIMEOUT,
            )
        elapsed = time.time() - start_time
        print_ok(f"Carga completada en {elapsed:.1f} segundos")

        if r.status_code == 200:
            return r.json()
        else:
            print_err(f"Error HTTP {r.status_code}: {r.text[:200]}")
            return None
    except requests.Timeout:
        print_err(f"Timeout después de {UPLOAD_TIMEOUT}s. El archivo puede ser muy grande.")
        print_info("Intentar con un CSV más pequeño o aumentar UPLOAD_TIMEOUT en el script.")
        return None
    except Exception as e:
        print_err(f"Error durante la carga: {e}")
        return None


# ─── PASO 4: Mostrar resumen ─────────────────────────────────────
def show_load_result(result: dict):
    print_step(4, "Resumen de la carga")
    print_ok(f"Insertados:   {result.get('insertados', 0):,} vuelos nuevos")
    print_info(f"Ya existían: {result.get('actualizados', 0):,} vuelos (omitidos)")
    print_info(f"Omitidos:    {result.get('omitidos', 0):,} filas inválidas")
    if result.get('errores', 0) > 0:
        print_err(f"Errores:     {result['errores']} filas con error")
        for e in result.get('detalle_errores', [])[:5]:
            print(f"    • {e}")
    print_info(result.get("nota", ""))


# ─── PASO 5: Verificar métricas ──────────────────────────────────
def verify_metrics(base_url: str):
    print_step(5, "Verificando métricas post-carga")
    try:
        r = requests.get(f"{base_url}/api/admin/dataset/metrics", timeout=30)
        data = r.json()
        resumen = data.get("resumen", {})
        print_ok(f"Total de vuelos:       {resumen.get('total_vuelos', 0):,}")
        print_info(f"Aeropuertos origen:    {resumen.get('origenes_distintos', 0)}")
        print_info(f"Aeropuertos destino:   {resumen.get('destinos_distintos', 0)}")
        print_info(f"Tipos de aeronave:     {resumen.get('aeronaves_distintas', 0)}")
        print_info(f"Total de asientos:     {resumen.get('total_asientos', 0):,}")
        print_info(f"Ocupación promedio:    {resumen.get('porcentaje_ocupacion', 0)}%")

        # Top rutas
        top_rutas = data.get("top_rutas", [])[:3]
        if top_rutas:
            print_info("Top 3 rutas:")
            for r_info in top_rutas:
                print(f"    • {r_info['origen']} → {r_info['destino']}: {r_info['frecuencia']} vuelos")

        # Buscar vuelo de ejemplo
        sample = requests.get(
            f"{base_url}/api/flights/search?origin=ATL&destination=DFW&departure_date=2026-04-20",
            timeout=10
        )
        vuelos_sample = sample.json().get("vuelos", [])
        if vuelos_sample:
            print_ok(f"Búsqueda ATL→DFW: {len(vuelos_sample)} vuelo(s) encontrado(s)")
            v = vuelos_sample[0]
            print_info(f"  Ejemplo: {v.get('numero_vuelo')} | Salida: {v.get('salida', '')[:16]} | "
                      f"Precio: ${v.get('precios', {}).get('economy', 0):.0f}")
        else:
            print_info("Búsqueda ATL→DFW: sin resultados para 2026-04-20 (verificar fechas del dataset)")

    except Exception as e:
        print_err(f"Error verificando métricas: {e}")


# ─── MAIN ────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Carga el dataset CSV de Aerolíneas Pavón"
    )
    parser.add_argument("--url", default=DEFAULT_URL, help=f"URL del backend (default: {DEFAULT_URL})")
    parser.add_argument("--csv", default=DEFAULT_CSV, help=f"Ruta al CSV (default: busca en raíz del proyecto)")
    parser.add_argument("--verify-only", action="store_true", help="Solo verificar el estado sin cargar")
    args = parser.parse_args()

    print("=" * 60)
    print("  CARGA DEL DATASET – AEROLÍNEAS PAVÓN")
    print("  Práctica 3: Sincronización de Procesos Distribuidos")
    print("=" * 60)

    # Paso 1: Backend disponible
    if not check_backend(args.url):
        sys.exit(1)

    # Paso 2: Estado inicial
    check_initial_state(args.url)

    if args.verify_only:
        verify_metrics(args.url)
        print("\n✓ Verificación completada.")
        sys.exit(0)

    # Paso 3: Cargar CSV
    result = load_csv(args.url, args.csv)
    if result is None:
        sys.exit(1)

    # Paso 4: Resumen
    show_load_result(result)

    # Paso 5: Verificar
    verify_metrics(args.url)

    print("\n" + "=" * 60)
    print("  ✓ CARGA COMPLETADA")
    print(f"  Frontend: http://localhost:3000")
    print(f"  Admin:    http://localhost:3000/admin")
    print(f"  API docs: {args.url}/api/docs")
    print("=" * 60)


if __name__ == "__main__":
    main()
