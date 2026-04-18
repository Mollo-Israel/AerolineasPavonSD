-- ============================================================
--  DATOS MAESTROS – Aerolíneas Pavón
--  Aeropuertos y aeronaves base del sistema.
--
--  IMPORTANTE PARA LA DEFENSA:
--  Este archivo SOLO contiene datos maestros (aeropuertos y aeronaves).
--  NO contiene vuelos. Los vuelos se cargan manualmente desde el CSV real
--  mediante: python scripts/load_dataset.py
--
--  Para modo demo de desarrollo (con vuelos precargados):
--    python scripts/load_demo_seed.py
-- ============================================================

-- ─────────────────────────────────────────────
--  AEROPUERTOS (Red latinoamericana + internacional)
-- ─────────────────────────────────────────────
INSERT INTO airports (id, iata_code, name, city, country, latitude, longitude, timezone) VALUES
-- Venezuela
('a0000001-0000-0000-0000-000000000001', 'CCS', 'Aeropuerto Internacional Simón Bolívar', 'Caracas', 'Venezuela', 10.6031, -66.9909, 'America/Caracas'),
('a0000001-0000-0000-0000-000000000002', 'MAR', 'Aeropuerto La Chinita', 'Maracaibo', 'Venezuela', 10.5582, -71.7278, 'America/Caracas'),
('a0000001-0000-0000-0000-000000000003', 'VLN', 'Aeropuerto Arturo Michelena', 'Valencia', 'Venezuela', 10.1497, -67.9284, 'America/Caracas'),
('a0000001-0000-0000-0000-000000000004', 'BRM', 'Aeropuerto Internacional Barquisimeto', 'Barquisimeto', 'Venezuela', 10.0427, -69.3586, 'America/Caracas'),
-- Colombia
('a0000001-0000-0000-0000-000000000005', 'BOG', 'Aeropuerto El Dorado', 'Bogotá', 'Colombia', 4.7016, -74.1469, 'America/Bogota'),
('a0000001-0000-0000-0000-000000000006', 'MDE', 'Aeropuerto José María Córdova', 'Medellín', 'Colombia', 6.1645, -75.4231, 'America/Bogota'),
('a0000001-0000-0000-0000-000000000007', 'CTG', 'Aeropuerto Rafael Núñez', 'Cartagena', 'Colombia', 10.4424, -75.5130, 'America/Bogota'),
-- Ecuador
('a0000001-0000-0000-0000-000000000008', 'UIO', 'Aeropuerto Mariscal Sucre', 'Quito', 'Ecuador', -0.1292, -78.3575, 'America/Guayaquil'),
('a0000001-0000-0000-0000-000000000009', 'GYE', 'Aeropuerto José Joaquín de Olmedo', 'Guayaquil', 'Ecuador', -2.1574, -79.8836, 'America/Guayaquil'),
-- Perú
('a0000001-0000-0000-0000-000000000010', 'LIM', 'Aeropuerto Jorge Chávez', 'Lima', 'Perú', -12.0219, -77.1143, 'America/Lima'),
-- Chile
('a0000001-0000-0000-0000-000000000011', 'SCL', 'Aeropuerto Arturo Merino Benítez', 'Santiago', 'Chile', -33.3930, -70.7858, 'America/Santiago'),
-- Argentina
('a0000001-0000-0000-0000-000000000012', 'EZE', 'Aeropuerto Internacional Ezeiza', 'Buenos Aires', 'Argentina', -34.8222, -58.5358, 'America/Argentina/Buenos_Aires'),
-- Brasil
('a0000001-0000-0000-0000-000000000013', 'GRU', 'Aeropuerto Internacional de Guarulhos', 'São Paulo', 'Brasil', -23.4356, -46.4731, 'America/Sao_Paulo'),
('a0000001-0000-0000-0000-000000000014', 'GIG', 'Aeropuerto Internacional Galeão', 'Río de Janeiro', 'Brasil', -22.8100, -43.2506, 'America/Sao_Paulo'),
-- México
('a0000001-0000-0000-0000-000000000015', 'MEX', 'Aeropuerto Internacional Benito Juárez', 'Ciudad de México', 'México', 19.4363, -99.0721, 'America/Mexico_City'),
-- España
('a0000001-0000-0000-0000-000000000016', 'MAD', 'Aeropuerto Adolfo Suárez Madrid-Barajas', 'Madrid', 'España', 40.4936, -3.5668, 'Europe/Madrid'),
('a0000001-0000-0000-0000-000000000017', 'BCN', 'Aeropuerto de Barcelona–El Prat', 'Barcelona', 'España', 41.2971, 2.0785, 'Europe/Madrid'),
-- Panamá
('a0000001-0000-0000-0000-000000000018', 'PTY', 'Aeropuerto Internacional de Tocumen', 'Ciudad de Panamá', 'Panamá', 9.0714, -79.3835, 'America/Panama'),
-- EE.UU.
('a0000001-0000-0000-0000-000000000019', 'MIA', 'Aeropuerto Internacional de Miami', 'Miami', 'Estados Unidos', 25.7959, -80.2870, 'America/New_York'),
-- República Dominicana
('a0000001-0000-0000-0000-000000000020', 'SDQ', 'Aeropuerto Internacional Las Américas', 'Santo Domingo', 'República Dominicana', 18.4297, -69.6689, 'America/Santo_Domingo')
ON CONFLICT (iata_code) DO NOTHING;

-- ─────────────────────────────────────────────
--  AERONAVES (flota fija de 50 aviones – Práctica 3)
--  1–6   => Airbus A380-800          (10 primera + 439 económica = 449)
--  7–24  => Boeing 777-300ER         (10 primera + 300 económica = 310)
--  25–35 => Airbus A350-900          (12 primera + 250 económica = 262)
--  36–50 => Boeing 787-9 Dreamliner  ( 8 primera + 220 económica = 228)
--  business_seats = 0 (el enunciado sólo exige primera y económica)
-- ─────────────────────────────────────────────
INSERT INTO aircraft (registration, model, manufacturer, total_seats, first_class_seats, business_seats, economy_seats) VALUES
-- Airbus A380-800 (rango 1–6)
('AP-001', 'Airbus A380-800', 'Airbus', 449, 10, 0, 439),
('AP-002', 'Airbus A380-800', 'Airbus', 449, 10, 0, 439),
('AP-003', 'Airbus A380-800', 'Airbus', 449, 10, 0, 439),
('AP-004', 'Airbus A380-800', 'Airbus', 449, 10, 0, 439),
('AP-005', 'Airbus A380-800', 'Airbus', 449, 10, 0, 439),
('AP-006', 'Airbus A380-800', 'Airbus', 449, 10, 0, 439),
-- Boeing 777-300ER (rango 7–24)
('AP-007', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-008', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-009', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-010', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-011', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-012', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-013', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-014', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-015', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-016', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-017', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-018', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-019', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-020', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-021', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-022', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-023', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
('AP-024', 'Boeing 777-300ER', 'Boeing', 310, 10, 0, 300),
-- Airbus A350-900 (rango 25–35)
('AP-025', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-026', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-027', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-028', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-029', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-030', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-031', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-032', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-033', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-034', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
('AP-035', 'Airbus A350-900', 'Airbus', 262, 12, 0, 250),
-- Boeing 787-9 Dreamliner (rango 36–50)
('AP-036', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-037', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-038', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-039', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-040', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-041', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-042', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-043', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-044', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-045', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-046', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-047', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-048', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-049', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220),
('AP-050', 'Boeing 787-9 Dreamliner', 'Boeing', 228, 8, 0, 220)
ON CONFLICT (registration) DO NOTHING;

-- ─────────────────────────────────────────────
--  FIN DEL SEED BASE
--  No hay vuelos precargados.
--  Cargar vuelos con: python scripts/load_dataset.py
-- ─────────────────────────────────────────────
