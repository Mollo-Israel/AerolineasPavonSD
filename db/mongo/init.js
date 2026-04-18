// ============================================================
//  INICIALIZACIÓN MONGODB – NODO 3
//  Aerolíneas Pavón – Sistema Distribuido
//  Rol: Almacén de eventos, documentos y sincronización
// ============================================================

db = db.getSiblingDB('aeropavon_nodo3');

// ─────────────────────────────────────────────
//  Colección: eventos_distribuidos
//  Almacena todos los eventos distribuidos con
//  relojes de Lamport y vectoriales
// ─────────────────────────────────────────────
db.createCollection('eventos_distribuidos', {
  validator: {
    $jsonSchema: {
      bsonType: 'object',
      required: ['event_type', 'entity_id', 'node_id', 'lamport_timestamp', 'vector_clock', 'payload', 'created_at'],
      properties: {
        event_type: { bsonType: 'string' },
        entity_type: { bsonType: 'string' },
        entity_id: { bsonType: 'string' },
        node_id: { bsonType: 'int' },
        lamport_timestamp: { bsonType: 'long' },
        vector_clock: { bsonType: 'object' },
        payload: { bsonType: 'object' },
        sync_status: { bsonType: 'string', enum: ['PENDING', 'SYNCED', 'FAILED', 'CONFLICT'] },
        created_at: { bsonType: 'date' }
      }
    }
  }
});

db.eventos_distribuidos.createIndex({ lamport_timestamp: 1 });
db.eventos_distribuidos.createIndex({ entity_id: 1 });
db.eventos_distribuidos.createIndex({ event_type: 1 });
db.eventos_distribuidos.createIndex({ node_id: 1 });
db.eventos_distribuidos.createIndex({ created_at: -1 });
db.eventos_distribuidos.createIndex({ sync_status: 1 });

// ─────────────────────────────────────────────
//  Colección: reservas_documento
//  Vista documental de reservas para consulta rápida
// ─────────────────────────────────────────────
db.createCollection('reservas_documento');
db.reservas_documento.createIndex({ booking_code: 1 }, { unique: true });
db.reservas_documento.createIndex({ flight_id: 1 });
db.reservas_documento.createIndex({ 'passenger.document_number': 1 });
db.reservas_documento.createIndex({ status: 1 });
db.reservas_documento.createIndex({ created_at: -1 });

// ─────────────────────────────────────────────
//  Colección: boletos_documento
//  Vista documental de boletos emitidos
// ─────────────────────────────────────────────
db.createCollection('boletos_documento');
db.boletos_documento.createIndex({ ticket_number: 1 }, { unique: true });
db.boletos_documento.createIndex({ flight_id: 1 });
db.boletos_documento.createIndex({ status: 1 });
db.boletos_documento.createIndex({ created_at: -1 });

// ─────────────────────────────────────────────
//  Colección: cola_sincronizacion
//  Eventos pendientes de sincronizar entre nodos
// ─────────────────────────────────────────────
db.createCollection('cola_sincronizacion');
db.cola_sincronizacion.createIndex({ priority: -1, created_at: 1 });
db.cola_sincronizacion.createIndex({ target_node: 1 });
db.cola_sincronizacion.createIndex({ status: 1 });

// TTL: eliminar eventos procesados después de 7 días
db.cola_sincronizacion.createIndex(
  { processed_at: 1 },
  { expireAfterSeconds: 604800, sparse: true }
);

// ─────────────────────────────────────────────
//  Colección: estado_nodos
//  Monitoreo del estado de cada nodo
// ─────────────────────────────────────────────
db.createCollection('estado_nodos');
db.estado_nodos.createIndex({ node_id: 1 }, { unique: true });

// Estado inicial de los 3 nodos
db.estado_nodos.insertMany([
  {
    node_id: 1,
    nombre: 'PostgreSQL Nodo 1 (Primario)',
    tipo: 'postgresql',
    host: 'postgres_node1',
    puerto: 5432,
    is_online: true,
    last_lamport: NumberLong(0),
    vector_clock: { '1': NumberLong(0), '2': NumberLong(0), '3': NumberLong(0) },
    last_sync_at: new Date(),
    eventos_pendientes: 0
  },
  {
    node_id: 2,
    nombre: 'PostgreSQL Nodo 2 (Réplica)',
    tipo: 'postgresql',
    host: 'postgres_node2',
    puerto: 5432,
    is_online: true,
    last_lamport: NumberLong(0),
    vector_clock: { '1': NumberLong(0), '2': NumberLong(0), '3': NumberLong(0) },
    last_sync_at: new Date(),
    eventos_pendientes: 0
  },
  {
    node_id: 3,
    nombre: 'MongoDB Nodo 3 (Eventos/NoSQL)',
    tipo: 'mongodb',
    host: 'mongodb_node3',
    puerto: 27017,
    is_online: true,
    last_lamport: NumberLong(0),
    vector_clock: { '1': NumberLong(0), '2': NumberLong(0), '3': NumberLong(0) },
    last_sync_at: new Date(),
    eventos_pendientes: 0
  }
]);

// ─────────────────────────────────────────────
//  Colección: metricas_vuelos
//  Agregados de métricas para dashboards
// ─────────────────────────────────────────────
db.createCollection('metricas_vuelos');
db.metricas_vuelos.createIndex({ flight_id: 1 }, { unique: true });
db.metricas_vuelos.createIndex({ updated_at: -1 });

print('✅ MongoDB Nodo 3 inicializado correctamente – Aerolíneas Pavón');
