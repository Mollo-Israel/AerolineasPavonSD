# Dataset de Vuelos – Aerolíneas Pavón

## Descripción del CSV

**Archivo**: `02 - Practica 3 Dataset Flights.csv`
**Filas**: 60.000 vuelos
**Formato**: CSV con cabecera, separador coma

### Columnas

| Columna | Tipo | Descripción | Ejemplo |
|---------|------|-------------|---------|
| `flight_date` | MM/DD/YY | Fecha de salida | `03/30/26` |
| `flight_time` | HH:MM | Hora de salida UTC | `17:33` |
| `origin` | IATA 3 letras | Aeropuerto de origen | `ATL` |
| `destination` | IATA 3 letras | Aeropuerto de destino | `DFW` |
| `aircraft_id` | Entero 1-50 | ID de la aeronave | `7` |
| `status` | Enum | Estado del vuelo | `DELAYED` |
| `gate` | Texto | Puerta de embarque | `G26` |

### Aeropuertos en el dataset (15 únicos)

| IATA | Ciudad | País |
|------|--------|------|
| AMS | Ámsterdam | Países Bajos |
| ATL | Atlanta | Estados Unidos |
| CAN | Guangzhou | China |
| DFW | Dallas | Estados Unidos |
| DXB | Dubái | Emiratos Árabes Unidos |
| FRA | Frankfurt | Alemania |
| IST | Estambul | Turquía |
| LAX | Los Ángeles | Estados Unidos |
| LON | Londres | Reino Unido |
| MAD | Madrid | España |
| PAR | París | Francia |
| PEK | Pekín | China |
| SAO | São Paulo | Brasil |
| SIN | Singapur | Singapur |
| TYO | Tokio | Japón |

### Aeronaves en el dataset (50 IDs, 1-50)

Los aircraft_id 1-50 se mapean a matriculas `AP-001` … `AP-050`, con modelos cíclicos:

| IDs | Modelo | Económica | Business | Primera |
|-----|--------|-----------|---------|---------|
| 1, 10, 19, 28, 37, 46 | Boeing 737-800 | 146 | 16 | 0 |
| 2, 11, 20, 29, 38, 47 | Airbus A320 | 144 | 24 | 0 |
| 3, 12, 21, 30, 39, 48 | Boeing 787-9 | 236 | 42 | 18 |
| 4, 13, 22, 31, 40, 49 | Airbus A330-300 | 247 | 36 | 12 |
| 5, 14, 23, 32, 41, 50 | Embraer E190 | 86 | 10 | 0 |
| 6, 15, 24, 33, 42 | Boeing 737 MAX 8 | 162 | 16 | 0 |
| 7, 16, 25, 34, 43 | Airbus A321neo | 200 | 20 | 0 |
| 8, 17, 26, 35, 44 | Airbus A350-900 | 293 | 48 | 28 |
| 9, 18, 27, 36, 45 | Boeing 777-300ER | 320 | 62 | 14 |

### Distribución de estados

| Status | Significado |
|--------|------------|
| SCHEDULED | Vuelo programado (futuro) |
| BOARDING | En proceso de embarque |
| DEPARTED | Despegó |
| IN_FLIGHT | En vuelo |
| LANDED | Aterrizó |
| DELAYED | Retrasado |
| CANCELLED | Cancelado |

---

## Proceso de carga

### Transformaciones aplicadas

1. **flight_date + flight_time** → `departure_time` (TIMESTAMPTZ UTC)
2. **aircraft_id** (int) → matrícula `AP-NNN` → UUID en tabla `aircraft`
3. **origin + destination** → coordenadas → distancia Haversine → `duration_minutes`
4. **departure_time + duration** → `arrival_time`
5. **Precios generados** según distancia:
   - Economy: `max(50, distancia_km × 0.07)`
   - Business: Economy × 2.3
   - Primera: Economy × 3.8 (solo vuelos > 2000 km)
6. **Número de vuelo**: `PA{n:06d}` secuencial
7. **Disponibilidad** de asientos: determinista según estado y hora

### Lo que NO hace el cargador

- **No crea asientos** durante la carga (se generan bajo demanda al consultar un vuelo)
- **No modifica vuelos existentes** (ON CONFLICT DO NOTHING)

### Verificación post-carga

```bash
# Total de vuelos
curl http://localhost:8000/api/admin/dataset/metrics | python -m json.tool

# Buscar vuelos ATL → DFW
curl "http://localhost:8000/api/flights/search?origin=ATL&destination=DFW&departure_date=2026-04-20"
```

---

## Comandos de carga

```bash
# Carga completa (recomendado)
python scripts/load_dataset.py

# Carga directa con curl
curl -X POST http://localhost:8000/api/loader/upload-csv \
     -F "file=@02 - Practica 3 Dataset Flights.csv" \
     --max-time 600

# Ver plantilla de columnas esperadas
curl http://localhost:8000/api/loader/template
```

---

## Datos semilla (pre-cargados sin CSV)

El sistema incluye 16 vuelos de prueba en la red latinoamericana:

| Vuelo | Ruta | Estado |
|-------|------|--------|
| AP101 | CCS → BOG | SCHEDULED |
| AP102 | CCS → BOG | SCHEDULED |
| AP201 | CCS → LIM | SCHEDULED |
| AP701 | CCS → MAD | SCHEDULED |
| AP301 | BOG → MEX | SCHEDULED |
| AP401 | LIM → SCL | SCHEDULED |
| AP501 | SCL → EZE | SCHEDULED |
| AP601 | GRU → MIA | SCHEDULED |
| AP901 | CCS → MAD | DELAYED |
| AP103 | CCS → BOG | BOARDING |
| ... | ... | ... |

Estos datos permiten probar el flujo completo sin cargar el CSV real.
