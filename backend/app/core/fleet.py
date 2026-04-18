"""
Flota estática de Aerolíneas Pavón – Práctica 3.

Única fuente de verdad de la flota (50 aeronaves fijas).
Reemplaza la antigua asignación cíclica por rangos fijos del aircraft_id del dataset.

Rangos del enunciado:
    1–6   => Airbus A380-800
    7–24  => Boeing 777-300ER
    25–35 => Airbus A350-900
    36–50 => Boeing 787-9 Dreamliner

Capacidades del enunciado (business = 0, no hay cabina business en la práctica):
    A380-800:   10 primera + 439 económica = 449
    B777-300ER: 10 primera + 300 económica = 310
    A350-900:   12 primera + 250 económica = 262
    B787-9:      8 primera + 220 económica = 228

Importar desde:
    - backend/app/api/routes/csv_loader.py  (creación de aircraft al cargar CSV)
    - scripts/seed_fleet.py                 (upsert idempotente de la flota)
    - tests
"""
from typing import TypedDict


class AircraftSpec(TypedDict):
    csv_id: int
    registration: str
    model_code: str
    name: str
    manufacturer: str
    first: int
    business: int
    economy: int
    total: int


FLEET_RANGES: list[tuple[int, int, str]] = [
    (1, 6, "A380-800"),
    (7, 24, "B777-300ER"),
    (25, 35, "A350-900"),
    (36, 50, "B787-9"),
]

MODELS: dict[str, dict] = {
    "A380-800": {
        "name": "Airbus A380-800",
        "manufacturer": "Airbus",
        "first": 10, "business": 0, "economy": 439,
    },
    "B777-300ER": {
        "name": "Boeing 777-300ER",
        "manufacturer": "Boeing",
        "first": 10, "business": 0, "economy": 300,
    },
    "A350-900": {
        "name": "Airbus A350-900",
        "manufacturer": "Airbus",
        "first": 12, "business": 0, "economy": 250,
    },
    "B787-9": {
        "name": "Boeing 787-9 Dreamliner",
        "manufacturer": "Boeing",
        "first": 8, "business": 0, "economy": 220,
    },
}

FLEET_SIZE = 50


def model_code_for(csv_id: int) -> str:
    """Resuelve el código del modelo a partir del aircraft_id del dataset."""
    if not 1 <= csv_id <= FLEET_SIZE:
        raise ValueError(f"aircraft_id fuera de rango [1,{FLEET_SIZE}]: {csv_id}")
    for lo, hi, code in FLEET_RANGES:
        if lo <= csv_id <= hi:
            return code
    raise ValueError(f"aircraft_id sin rango definido: {csv_id}")


def capacity_for(csv_id: int) -> AircraftSpec:
    """Retorna la ficha completa de la aeronave: modelo, matrícula y capacidades."""
    code = model_code_for(csv_id)
    m = MODELS[code]
    return AircraftSpec(
        csv_id=csv_id,
        registration=registration_for(csv_id),
        model_code=code,
        name=m["name"],
        manufacturer=m["manufacturer"],
        first=m["first"],
        business=m["business"],
        economy=m["economy"],
        total=m["first"] + m["business"] + m["economy"],
    )


def registration_for(csv_id: int) -> str:
    """Matrícula canónica: AP-001 ... AP-050."""
    if not 1 <= csv_id <= FLEET_SIZE:
        raise ValueError(f"aircraft_id fuera de rango [1,{FLEET_SIZE}]: {csv_id}")
    return f"AP-{csv_id:03d}"


def all_aircraft() -> list[AircraftSpec]:
    """Flota explícita de 50 aeronaves para seeding."""
    return [capacity_for(i) for i in range(1, FLEET_SIZE + 1)]


def distribution() -> dict[str, int]:
    """Conteo esperado por modelo (para validación y defensa)."""
    out: dict[str, int] = {}
    for spec in all_aircraft():
        out[spec["name"]] = out.get(spec["name"], 0) + 1
    return out
