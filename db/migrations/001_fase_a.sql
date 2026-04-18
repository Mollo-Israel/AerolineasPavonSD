-- ============================================================
--  Migración 001 – Fase A: flota estática y carga real
--  Aerolíneas Pavón – Sistema Distribuido
--
--  Aplicable a BDs ya creadas (donde 02_seed_data.sql no corre
--  una segunda vez). Seguro y re-ejecutable.
-- ============================================================

BEGIN;

-- 1) Defaults coherentes con el enunciado (business = 0, sin cabina business)
--    Cambio COSMÉTICO: no afecta datos existentes, solo futuras inserciones
--    sin valor explícito.
ALTER TABLE aircraft ALTER COLUMN business_seats    SET DEFAULT 0;
ALTER TABLE aircraft ALTER COLUMN first_class_seats SET DEFAULT 0;
ALTER TABLE aircraft ALTER COLUMN total_seats       SET DEFAULT 0;
ALTER TABLE aircraft ALTER COLUMN economy_seats     SET DEFAULT 0;

ALTER TABLE flights ALTER COLUMN seats_business_total      SET DEFAULT 0;
ALTER TABLE flights ALTER COLUMN seats_business_available  SET DEFAULT 0;
ALTER TABLE flights ALTER COLUMN seats_first_total         SET DEFAULT 0;
ALTER TABLE flights ALTER COLUMN seats_first_available     SET DEFAULT 0;
ALTER TABLE flights ALTER COLUMN seats_economy_total       SET DEFAULT 0;
ALTER TABLE flights ALTER COLUMN seats_economy_available   SET DEFAULT 0;

-- 2) UNIQUE sobre flight_number (el loader ahora hace ON CONFLICT explícito)
--    Seguro porque todas las filas actuales tienen flight_number distinto.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'flights_flight_number_key'
    ) THEN
        ALTER TABLE flights
            ADD CONSTRAINT flights_flight_number_key UNIQUE (flight_number);
    END IF;
END $$;

-- 3) Secuencia dedicada al flight_number del loader
CREATE SEQUENCE IF NOT EXISTS flight_number_seq START 1;

-- 3b) Columna gate en flights: el schema oficial (01_node1_schema.sql) la
--     incluye, pero las BDs creadas antes de esa edición no la tienen.
--     ADD COLUMN IF NOT EXISTS es idempotente y preserva todos los datos.
ALTER TABLE flights ADD COLUMN IF NOT EXISTS gate VARCHAR(10);

-- 4) Limpieza del seed demo previo (vuelos AP*, aeronaves YV-*)
--    Los 16 vuelos AP101/AP201/... y las 7 aeronaves YV-P0xx NO provienen
--    del dataset del enunciado. Se retiran para que la base quede poblada
--    exclusivamente por la flota nueva (AP-001..AP-050) y los vuelos PA*
--    del CSV. El CASCADE en seats se encarga del mapa de asientos viejo.
DELETE FROM tickets  WHERE flight_id IN (SELECT id FROM flights WHERE flight_number LIKE 'AP%');
DELETE FROM bookings WHERE flight_id IN (SELECT id FROM flights WHERE flight_number LIKE 'AP%');
DELETE FROM seats    WHERE flight_id IN (SELECT id FROM flights WHERE flight_number LIKE 'AP%');
DELETE FROM flights  WHERE flight_number LIKE 'AP%';
DELETE FROM aircraft WHERE registration LIKE 'YV-%';

COMMIT;
