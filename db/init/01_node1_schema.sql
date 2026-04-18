-- ============================================================
--  ESQUEMA DE BASE DE DATOS – AEROLÍNEAS PAVÓN
--  Nodo 1 (Principal) y Nodo 2 (Réplica sincronizada)
--  Sistema Distribuido con sincronización Lamport/Vectorial
-- ============================================================

-- Extensiones necesarias
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ─────────────────────────────────────────────
--  AEROPUERTOS
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS airports (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    iata_code    CHAR(3) NOT NULL UNIQUE,
    name         VARCHAR(200) NOT NULL,
    city         VARCHAR(100) NOT NULL,
    country      VARCHAR(100) NOT NULL,
    latitude     DECIMAL(9,6),
    longitude    DECIMAL(9,6),
    timezone     VARCHAR(50) DEFAULT 'UTC',
    created_at   TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_airports_iata ON airports(iata_code);
CREATE INDEX IF NOT EXISTS idx_airports_city ON airports USING gin(city gin_trgm_ops);

-- ─────────────────────────────────────────────
--  AERONAVES
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS aircraft (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    registration    VARCHAR(20) NOT NULL UNIQUE,
    model           VARCHAR(100) NOT NULL,
    manufacturer    VARCHAR(100),
    total_seats     INTEGER NOT NULL DEFAULT 180,
    first_class_seats     INTEGER NOT NULL DEFAULT 12,
    business_seats  INTEGER NOT NULL DEFAULT 24,
    economy_seats   INTEGER NOT NULL DEFAULT 144,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ─────────────────────────────────────────────
--  VUELOS
-- ─────────────────────────────────────────────
CREATE TYPE flight_status AS ENUM (
    'SCHEDULED', 'BOARDING', 'DEPARTED',
    'IN_FLIGHT', 'LANDED', 'ARRIVED',
    'DELAYED', 'CANCELLED'
);

CREATE TABLE IF NOT EXISTS flights (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    flight_number       VARCHAR(10) NOT NULL,
    origin_airport_id   UUID NOT NULL REFERENCES airports(id),
    destination_airport_id UUID NOT NULL REFERENCES airports(id),
    aircraft_id         UUID REFERENCES aircraft(id),
    departure_time      TIMESTAMPTZ NOT NULL,
    arrival_time        TIMESTAMPTZ NOT NULL,
    duration_minutes    INTEGER GENERATED ALWAYS AS (
                            EXTRACT(EPOCH FROM (arrival_time - departure_time))::INTEGER / 60
                        ) STORED,
    status              flight_status NOT NULL DEFAULT 'SCHEDULED',
    -- Precios por clase
    price_economy       DECIMAL(10,2) NOT NULL,
    price_business      DECIMAL(10,2),
    price_first         DECIMAL(10,2),
    -- Disponibilidad de asientos
    seats_economy_total     INTEGER NOT NULL DEFAULT 144,
    seats_economy_available INTEGER NOT NULL DEFAULT 144,
    seats_business_total    INTEGER NOT NULL DEFAULT 24,
    seats_business_available INTEGER NOT NULL DEFAULT 24,
    seats_first_total       INTEGER NOT NULL DEFAULT 12,
    seats_first_available   INTEGER NOT NULL DEFAULT 12,
    -- Puerta de embarque
    gate                VARCHAR(10),
    -- Metadatos de sincronización distribuida
    lamport_timestamp   BIGINT NOT NULL DEFAULT 0,
    node_origin         SMALLINT NOT NULL DEFAULT 1,
    version             INTEGER NOT NULL DEFAULT 1,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_times CHECK (arrival_time > departure_time),
    CONSTRAINT chk_economy CHECK (seats_economy_available >= 0 AND seats_economy_available <= seats_economy_total),
    CONSTRAINT chk_business CHECK (seats_business_available >= 0 AND seats_business_available <= seats_business_total),
    CONSTRAINT chk_first CHECK (seats_first_available >= 0 AND seats_first_available <= seats_first_total)
);

CREATE INDEX IF NOT EXISTS idx_flights_number ON flights(flight_number);
CREATE INDEX IF NOT EXISTS idx_flights_origin ON flights(origin_airport_id);
CREATE INDEX IF NOT EXISTS idx_flights_destination ON flights(destination_airport_id);
CREATE INDEX IF NOT EXISTS idx_flights_departure ON flights(departure_time);
CREATE INDEX IF NOT EXISTS idx_flights_status ON flights(status);

-- ─────────────────────────────────────────────
--  ASIENTOS
-- ─────────────────────────────────────────────
CREATE TYPE seat_class AS ENUM ('ECONOMY', 'BUSINESS', 'FIRST');
CREATE TYPE seat_status AS ENUM ('AVAILABLE', 'RESERVED', 'SOLD', 'BLOCKED');

CREATE TABLE IF NOT EXISTS seats (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    flight_id   UUID NOT NULL REFERENCES flights(id) ON DELETE CASCADE,
    seat_number VARCHAR(4) NOT NULL,
    class       seat_class NOT NULL,
    status      seat_status NOT NULL DEFAULT 'AVAILABLE',
    -- Metadatos de sincronización
    lamport_timestamp   BIGINT NOT NULL DEFAULT 0,
    reserved_until      TIMESTAMPTZ,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(flight_id, seat_number)
);

CREATE INDEX IF NOT EXISTS idx_seats_flight ON seats(flight_id);
CREATE INDEX IF NOT EXISTS idx_seats_status ON seats(status);

-- ─────────────────────────────────────────────
--  PASAJEROS (datos mínimos para el flujo)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS passengers (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_number VARCHAR(30) NOT NULL,
    document_type   VARCHAR(20) NOT NULL DEFAULT 'DNI',
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(200) NOT NULL,
    phone           VARCHAR(30),
    nationality     VARCHAR(100),
    birth_date      DATE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(document_type, document_number)
);

CREATE INDEX IF NOT EXISTS idx_passengers_doc ON passengers(document_number);
CREATE INDEX IF NOT EXISTS idx_passengers_email ON passengers(email);

-- ─────────────────────────────────────────────
--  RESERVAS
-- ─────────────────────────────────────────────
CREATE TYPE booking_status AS ENUM (
    'PENDING', 'CONFIRMED', 'CANCELLED', 'REFUNDED', 'EXPIRED'
);

CREATE TABLE IF NOT EXISTS bookings (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    booking_code        VARCHAR(8) NOT NULL UNIQUE,
    flight_id           UUID NOT NULL REFERENCES flights(id),
    passenger_id        UUID NOT NULL REFERENCES passengers(id),
    seat_id             UUID REFERENCES seats(id),
    class               seat_class NOT NULL,
    status              booking_status NOT NULL DEFAULT 'PENDING',
    price_paid          DECIMAL(10,2),
    -- Metadatos de sincronización distribuida
    lamport_timestamp   BIGINT NOT NULL DEFAULT 0,
    vector_clock        JSONB NOT NULL DEFAULT '{"1":0,"2":0,"3":0}',
    node_origin         SMALLINT NOT NULL DEFAULT 1,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    expires_at          TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '15 minutes')
);

CREATE INDEX IF NOT EXISTS idx_bookings_code ON bookings(booking_code);
CREATE INDEX IF NOT EXISTS idx_bookings_flight ON bookings(flight_id);
CREATE INDEX IF NOT EXISTS idx_bookings_passenger ON bookings(passenger_id);
CREATE INDEX IF NOT EXISTS idx_bookings_status ON bookings(status);

-- ─────────────────────────────────────────────
--  BOLETOS / TICKETS (Venta confirmada)
-- ─────────────────────────────────────────────
CREATE TYPE ticket_status AS ENUM (
    'ACTIVE', 'USED', 'REFUND_REQUESTED', 'REFUNDED', 'CANCELLED'
);

CREATE TABLE IF NOT EXISTS tickets (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ticket_number       VARCHAR(13) NOT NULL UNIQUE,
    booking_id          UUID NOT NULL REFERENCES bookings(id),
    flight_id           UUID NOT NULL REFERENCES flights(id),
    passenger_id        UUID NOT NULL REFERENCES passengers(id),
    seat_id             UUID REFERENCES seats(id),
    class               seat_class NOT NULL,
    status              ticket_status NOT NULL DEFAULT 'ACTIVE',
    price_paid          DECIMAL(10,2) NOT NULL,
    -- Devolución (consistencia eventual configurada)
    refund_requested_at TIMESTAMPTZ,
    refund_completed_at TIMESTAMPTZ,
    refund_reason       TEXT,
    -- Metadatos de sincronización distribuida
    lamport_timestamp   BIGINT NOT NULL DEFAULT 0,
    vector_clock        JSONB NOT NULL DEFAULT '{"1":0,"2":0,"3":0}',
    node_origin         SMALLINT NOT NULL DEFAULT 1,
    pdf_path            VARCHAR(500),
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tickets_number ON tickets(ticket_number);
CREATE INDEX IF NOT EXISTS idx_tickets_booking ON tickets(booking_id);
CREATE INDEX IF NOT EXISTS idx_tickets_flight ON tickets(flight_id);
CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);

-- ─────────────────────────────────────────────
--  EVENTOS DISTRIBUIDOS (Log de Lamport)
-- ─────────────────────────────────────────────
CREATE TYPE event_type AS ENUM (
    'SEAT_RESERVED',
    'BOOKING_CONFIRMED',
    'TICKET_ISSUED',
    'BOOKING_CANCELLED',
    'REFUND_REQUESTED',
    'REFUND_COMPLETED',
    'FLIGHT_STATUS_CHANGED',
    'NODE_SYNC',
    'CONFLICT_DETECTED',
    'CONFLICT_RESOLVED'
);

CREATE TYPE sync_status AS ENUM ('PENDING', 'SYNCED', 'FAILED', 'CONFLICT');

CREATE TABLE IF NOT EXISTS distributed_events (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_type          event_type NOT NULL,
    entity_type         VARCHAR(50) NOT NULL,
    entity_id           UUID NOT NULL,
    node_id             SMALLINT NOT NULL,
    lamport_timestamp   BIGINT NOT NULL,
    vector_clock        JSONB NOT NULL DEFAULT '{"1":0,"2":0,"3":0}',
    payload             JSONB NOT NULL DEFAULT '{}',
    sync_status         sync_status NOT NULL DEFAULT 'PENDING',
    synced_to_node2     BOOLEAN DEFAULT FALSE,
    synced_to_node3     BOOLEAN DEFAULT FALSE,
    conflict_info       JSONB,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_type ON distributed_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_entity ON distributed_events(entity_id);
CREATE INDEX IF NOT EXISTS idx_events_lamport ON distributed_events(lamport_timestamp);
CREATE INDEX IF NOT EXISTS idx_events_sync ON distributed_events(sync_status);
CREATE INDEX IF NOT EXISTS idx_events_node ON distributed_events(node_id);

-- ─────────────────────────────────────────────
--  TABLA DE SINCRONIZACIÓN ENTRE NODOS
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS node_sync_state (
    id              SERIAL PRIMARY KEY,
    node_id         SMALLINT NOT NULL UNIQUE,
    last_lamport    BIGINT NOT NULL DEFAULT 0,
    vector_clock    JSONB NOT NULL DEFAULT '{"1":0,"2":0,"3":0}',
    last_sync_at    TIMESTAMPTZ,
    is_online       BOOLEAN DEFAULT TRUE,
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Estado inicial de los 3 nodos
INSERT INTO node_sync_state (node_id, last_lamport, vector_clock, is_online)
VALUES
    (1, 0, '{"1":0,"2":0,"3":0}', TRUE),
    (2, 0, '{"1":0,"2":0,"3":0}', TRUE),
    (3, 0, '{"1":0,"2":0,"3":0}', TRUE)
ON CONFLICT (node_id) DO NOTHING;

-- ─────────────────────────────────────────────
--  TRIGGER: Actualizar updated_at automáticamente
-- ─────────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_flights_updated_at
    BEFORE UPDATE ON flights
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER trg_bookings_updated_at
    BEFORE UPDATE ON bookings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER trg_tickets_updated_at
    BEFORE UPDATE ON tickets
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER trg_seats_updated_at
    BEFORE UPDATE ON seats
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
