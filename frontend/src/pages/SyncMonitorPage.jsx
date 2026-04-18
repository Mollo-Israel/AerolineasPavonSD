import { useState, useEffect } from 'react'
import { syncApi, adminApi } from '../services/api'
import { RefreshCw, ArrowLeft, Activity, Database, Cpu, Zap, AlertTriangle, ServerCrash } from 'lucide-react'
import { Link } from 'react-router-dom'
import toast from 'react-hot-toast'
import clsx from 'clsx'

const EVENT_COLORS = {
  SEAT_RESERVED:          '#C9A84C',
  BOOKING_CONFIRMED:      '#10B981',
  TICKET_ISSUED:          '#3B82F6',
  BOOKING_CANCELLED:      '#EF4444',
  REFUND_REQUESTED:       '#F59E0B',
  REFUND_COMPLETED:       '#8B5CF6',
  FLIGHT_STATUS_CHANGED:  '#6366F1',
  NODE_SYNC:              '#94A3B8',
  CONFLICT_DETECTED:      '#DC2626',
  CONFLICT_RESOLVED:      '#059669',
}

const EVENT_LABELS = {
  SEAT_RESERVED:         'Asiento reservado',
  BOOKING_CONFIRMED:     'Reserva confirmada',
  TICKET_ISSUED:         'Boleto emitido',
  BOOKING_CANCELLED:     'Reserva cancelada',
  REFUND_REQUESTED:      'Devolución solicitada',
  REFUND_COMPLETED:      'Devolución completada',
  FLIGHT_STATUS_CHANGED: 'Estado de vuelo cambiado',
  NODE_SYNC:             'Sincronización de nodo',
  CONFLICT_DETECTED:     'CONFLICTO DETECTADO',
  CONFLICT_RESOLVED:     'Conflicto resuelto',
}

export default function SyncMonitorPage() {
  const [state, setState] = useState(null)
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)
  const [simulating, setSimulating] = useState(false)
  const [simulatingFail, setSimulatingFail] = useState(false)
  const [autoRefresh, setAutoRefresh] = useState(false)
  const [lastConflict, setLastConflict] = useState(null)
  const [lastFailSim, setLastFailSim] = useState(null)

  useEffect(() => { loadAll() }, [])

  useEffect(() => {
    if (!autoRefresh) return
    const interval = setInterval(loadAll, 5000)
    return () => clearInterval(interval)
  }, [autoRefresh])

  async function loadAll() {
    setLoading(true)
    try {
      const [syncState, eventsData] = await Promise.all([
        syncApi.getState(),
        adminApi.getSyncEvents(50),
      ])
      setState(syncState)
      setEvents(eventsData.eventos || [])
    } catch (e) {
      toast.error('Error cargando estado de sincronización')
    } finally {
      setLoading(false)
    }
  }

  async function handleSync() {
    setSyncing(true)
    try {
      const result = await syncApi.triggerSync()
      toast.success(`Sincronización completada: ${result.eventos_sincronizados} eventos propagados`)
      loadAll()
    } catch (e) {
      toast.error('Error en la sincronización: ' + e.message)
    } finally {
      setSyncing(false)
    }
  }

  async function handleSimulateConflict() {
    setSimulating(true)
    try {
      const result = await syncApi.simulateConflict()
      setLastConflict(result)
      toast.success('Conflicto simulado y resuelto. Ver detalles abajo.')
      setTimeout(loadAll, 800)
    } catch (e) {
      toast.error('Error simulando conflicto: ' + e.message)
    } finally {
      setSimulating(false)
    }
  }

  async function handleSimulateNodeFailure() {
    setSimulatingFail(true)
    try {
      const result = await syncApi.simulateNodeFailure()
      setLastFailSim(result)
      toast.success('Simulación de caída registrada. Ver detalles abajo.')
      setTimeout(loadAll, 800)
    } catch (e) {
      toast.error('Error: ' + e.message)
    } finally {
      setSimulatingFail(false)
    }
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
      {/* Header */}
      <div className="flex items-center gap-3 mb-6">
        <Link to="/admin" className="p-2 rounded-lg hover:bg-gray-100">
          <ArrowLeft className="w-5 h-5 text-gray-600" />
        </Link>
        <div className="flex-1">
          <h1 className="section-title">Monitor de Sincronización Distribuida</h1>
          <p className="text-gray-500 text-sm">
            Relojes de Lamport y Vectoriales — 3 nodos activos
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-sm text-gray-600 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={e => setAutoRefresh(e.target.checked)}
              className="rounded"
            />
            Auto-refresh (5s)
          </label>
          <button onClick={loadAll} disabled={loading} className="btn-outline p-2" title="Actualizar">
            <RefreshCw className={clsx('w-4 h-4', loading && 'animate-spin')} />
          </button>
          <button
            onClick={handleSync}
            disabled={syncing}
            className="btn-secondary flex items-center gap-2 text-sm py-2"
          >
            <Activity className={clsx('w-4 h-4', syncing && 'animate-pulse')} />
            {syncing ? 'Sincronizando...' : 'Sincronizar ahora'}
          </button>
        </div>
      </div>

      {/* ─── BOTONES DE DEMO ──────────────────────── */}
      <div className="card p-5 mb-6 border-l-4 border-gold-400">
        <h2 className="font-semibold text-navy-800 mb-3 flex items-center gap-2">
          <Zap className="w-4 h-4 text-gold-500" />
          Escenarios de demo distribuida
        </h2>
        <p className="text-sm text-gray-500 mb-4">
          Estos botones generan eventos reales en el sistema distribuido para demostrar
          los mecanismos de sincronización y resolución de conflictos.
        </p>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleSimulateConflict}
            disabled={simulating}
            className="flex items-center gap-2 px-5 py-2.5 bg-red-600 hover:bg-red-500 text-white
                       rounded-xl font-semibold text-sm transition-all active:scale-95 shadow-md"
          >
            <AlertTriangle className={clsx('w-4 h-4', simulating && 'animate-pulse')} />
            {simulating ? 'Simulando...' : 'Simular conflicto de doble reserva'}
          </button>
          <button
            onClick={handleSimulateNodeFailure}
            disabled={simulatingFail}
            className="flex items-center gap-2 px-5 py-2.5 bg-orange-600 hover:bg-orange-500 text-white
                       rounded-xl font-semibold text-sm transition-all active:scale-95 shadow-md"
          >
            <ServerCrash className={clsx('w-4 h-4', simulatingFail && 'animate-pulse')} />
            {simulatingFail ? 'Simulando...' : 'Simular caída de Nodo 2'}
          </button>
        </div>
      </div>

      {/* ─── RESULTADO CONFLICTO ──────────────────── */}
      {lastConflict && (
        <div className="card p-5 mb-6 bg-red-50 border border-red-200 animate-slide-up">
          <div className="flex items-center gap-2 mb-3">
            <div className="w-8 h-8 bg-red-100 rounded-lg flex items-center justify-center">
              <AlertTriangle className="w-4 h-4 text-red-600" />
            </div>
            <h3 className="font-semibold text-red-800">Conflicto detectado y resuelto</h3>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-gray-500 mb-1">Descripción</p>
              <p className="text-gray-800 text-xs">{lastConflict.descripcion}</p>
            </div>
            <div>
              <p className="text-gray-500 mb-1">Relación causal</p>
              <span className="badge badge-danger">{lastConflict.relacion_causal}</span>
              {lastConflict.es_concurrente && (
                <span className="ml-2 text-xs text-red-600 font-semibold">⚠ Eventos concurrentes detectados</span>
              )}
            </div>
            <div>
              <p className="text-gray-500 mb-1">Relojes vectoriales (incomparables)</p>
              <div className="font-mono text-xs bg-white rounded-lg p-2 border border-red-100">
                <p className="text-blue-700">N1: {JSON.stringify(lastConflict.relojes?.nodo1?.vector_clock)}</p>
                <p className="text-orange-700">N2: {JSON.stringify(lastConflict.relojes?.nodo2?.vector_clock)}</p>
              </div>
            </div>
            <div>
              <p className="text-gray-500 mb-1">Resolución</p>
              <div className="bg-green-50 rounded-lg p-2 border border-green-200 text-xs">
                <p className="font-semibold text-green-800">Política: {lastConflict.resolucion?.politica}</p>
                <p className="text-green-700 mt-1">
                  Ganador: <strong>Nodo {lastConflict.resolucion?.ganador?.nodo}</strong>
                  {' — '}{lastConflict.resolucion?.ganador?.razon}
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ─── RESULTADO CAÍDA DE NODO ──────────────── */}
      {lastFailSim && (
        <div className="card p-5 mb-6 bg-orange-50 border border-orange-200 animate-slide-up">
          <div className="flex items-center gap-2 mb-3">
            <div className="w-8 h-8 bg-orange-100 rounded-lg flex items-center justify-center">
              <ServerCrash className="w-4 h-4 text-orange-600" />
            </div>
            <h3 className="font-semibold text-orange-800">Simulación de caída de nodo registrada</h3>
          </div>
          <div className="text-sm space-y-1">
            <p className="text-gray-600">{lastFailSim.descripcion}</p>
            <div className="flex gap-4 text-xs mt-2">
              <span className="badge badge-danger">Nodo {lastFailSim.nodo_afectado} ({lastFailSim.tipo})</span>
              <span className="text-orange-700 font-medium">{lastFailSim.impacto}</span>
            </div>
            <p className="text-xs text-gray-500 mt-2">
              Recuperación: <code className="bg-gray-100 px-1 rounded">{lastFailSim.recuperacion}</code>
            </p>
          </div>
        </div>
      )}

      {/* ─── ESTADO DE RELOJES ────────────────────── */}
      {state && (
        <div className="card p-5 mb-6 bg-navy-800 text-white">
          <div className="flex items-center gap-2 mb-4">
            <Cpu className="w-5 h-5 text-gold-400" />
            <h2 className="font-semibold text-gold-400">Estado del Sistema de Relojes</h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-navy-700 rounded-xl p-4">
              <p className="text-gray-400 text-xs mb-1">Reloj de Lamport – Nodo 1</p>
              <p className="text-3xl font-display font-bold text-gold-400">
                {state.reloj_lamport_actual}
              </p>
              <p className="text-xs text-gray-500 mt-1">Nodo {state.nodo_actual} – Contador lógico global</p>
            </div>
            <div className="bg-navy-700 rounded-xl p-4">
              <p className="text-gray-400 text-xs mb-1">Reloj Vectorial – Nodo 1</p>
              <div className="font-mono text-sm text-gold-300 mt-2">
                {Object.entries(state.vector_clock_actual || {}).map(([k, v]) => (
                  <div key={k} className="flex justify-between">
                    <span className="text-gray-400">Nodo {k}:</span>
                    <span className="font-bold">{v}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="bg-navy-700 rounded-xl p-4">
              <p className="text-gray-400 text-xs mb-1">Cola de Sincronización</p>
              <p className="text-3xl font-display font-bold text-gold-400">
                {(state.cola_sincronizacion?.pendientes_postgres || 0) +
                 (state.cola_sincronizacion?.pendientes_mongodb || 0)}
              </p>
              <p className="text-xs text-gray-500 mt-1">Eventos pendientes de propagación</p>
              <div className="text-xs text-gray-400 mt-2 space-y-0.5">
                <p>PostgreSQL: {state.cola_sincronizacion?.pendientes_postgres || 0}</p>
                <p>MongoDB: {state.cola_sincronizacion?.pendientes_mongodb || 0}</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ─── ESTADO POR NODO ──────────────────────── */}
      {state?.estado_nodos && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          {state.estado_nodos.map(node => (
            <div
              key={node.nodo_id}
              className={clsx(
                'card p-5 border-l-4',
                node.en_linea ? 'border-green-400' : 'border-red-400'
              )}
            >
              <div className="flex items-center gap-2 mb-3">
                <div className={clsx(
                  'w-3 h-3 rounded-full',
                  node.en_linea ? 'bg-green-400 animate-pulse' : 'bg-red-400'
                )} />
                <span className="font-semibold text-navy-800">Nodo {node.nodo_id}</span>
                <span className={clsx(
                  'badge text-xs',
                  node.en_linea ? 'badge-success' : 'badge-danger'
                )}>
                  {node.en_linea ? 'En línea' : 'Desconectado'}
                </span>
              </div>
              <div className="space-y-2 text-sm">
                <div>
                  <span className="text-gray-400 text-xs">Lamport:</span>
                  <span className="ml-2 font-mono font-bold text-navy-700">{node.lamport}</span>
                </div>
                <div>
                  <span className="text-gray-400 text-xs">Vector Clock:</span>
                  <div className="ml-2 font-mono text-xs text-navy-600">
                    {Object.entries(node.vector_clock || {}).map(([k, v]) => (
                      <span key={k} className="mr-2">{k}:{v}</span>
                    ))}
                  </div>
                </div>
                {node.ultima_sync && (
                  <div>
                    <span className="text-gray-400 text-xs">Última sync:</span>
                    <span className="ml-2 text-xs text-gray-600">{node.ultima_sync.substring(0, 16)}</span>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ─── CONECTIVIDAD ─────────────────────────── */}
      {state?.conectividad && (
        <div className="card p-5 mb-6">
          <h3 className="font-semibold text-navy-800 mb-4 flex items-center gap-2">
            <Database className="w-4 h-4 text-navy-500" />
            Conectividad a las Bases de Datos
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
            {[
              { key: 'nodo1', label: 'Nodo 1 – PostgreSQL Principal', role: 'Escrituras críticas' },
              { key: 'nodo2', label: 'Nodo 2 – PostgreSQL Réplica', role: 'Lecturas y resiliencia' },
              { key: 'nodo3', label: 'Nodo 3 – MongoDB Eventos', role: 'Eventos y trazabilidad' },
            ].map(n => {
              const info = state.conectividad[n.key]
              return (
                <div
                  key={n.key}
                  className={clsx(
                    'p-4 rounded-xl border',
                    info?.online
                      ? 'bg-green-50 border-green-200'
                      : 'bg-red-50 border-red-200'
                  )}
                >
                  <div className="flex items-center gap-2 mb-1">
                    <div className={clsx(
                      'w-2.5 h-2.5 rounded-full',
                      info?.online ? 'bg-green-500 animate-pulse' : 'bg-red-500'
                    )} />
                    <span className="font-medium">{n.label}</span>
                  </div>
                  <p className="text-xs text-gray-500 mb-1">{n.role}</p>
                  {info?.version && <p className="text-xs text-gray-500 truncate">{info.version}</p>}
                  {info?.error && <p className="text-xs text-red-500">{info.error}</p>}
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* ─── LOG DE EVENTOS ───────────────────────── */}
      <div className="card p-5">
        <h3 className="font-semibold text-navy-800 mb-4">
          Log de Eventos Distribuidos
          <span className="ml-2 text-xs text-gray-400 font-normal">(Últimos 50)</span>
        </h3>

        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-gray-100 text-gray-400 uppercase tracking-wider">
                <th className="text-left py-2 font-medium">Tipo</th>
                <th className="text-left py-2 font-medium">Entidad</th>
                <th className="text-left py-2 font-medium">Nodo</th>
                <th className="text-right py-2 font-medium">Lamport</th>
                <th className="text-left py-2 font-medium">Vector Clock</th>
                <th className="text-left py-2 font-medium">Sync</th>
                <th className="text-left py-2 font-medium">Fecha</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {events.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-center py-8 text-gray-400">
                    Sin eventos registrados aún. Realiza una reserva o usa los botones de demo.
                  </td>
                </tr>
              ) : (
                events.map((ev, i) => (
                  <tr
                    key={i}
                    className={clsx(
                      'hover:bg-gray-50 transition-colors',
                      (ev.tipo === 'CONFLICT_DETECTED') && 'bg-red-50',
                      (ev.tipo === 'CONFLICT_RESOLVED') && 'bg-green-50',
                    )}
                  >
                    <td className="py-2.5">
                      <span
                        className="inline-block w-2 h-2 rounded-full mr-1.5"
                        style={{ background: EVENT_COLORS[ev.tipo] || '#94A3B8' }}
                      />
                      <span className="font-mono font-medium" title={EVENT_LABELS[ev.tipo]}>
                        {ev.tipo}
                      </span>
                    </td>
                    <td className="py-2.5 font-mono text-gray-500">
                      {ev.entidad}/{ev.entidad_id?.substring(0, 8)}
                    </td>
                    <td className="py-2.5">
                      <span className="badge badge-navy">N{ev.nodo}</span>
                    </td>
                    <td className="py-2.5 text-right font-mono font-bold text-navy-600">
                      {ev.lamport}
                    </td>
                    <td className="py-2.5 font-mono text-gray-400">
                      {JSON.stringify(ev.vector_clock)?.substring(0, 22)}...
                    </td>
                    <td className="py-2.5">
                      <span className={clsx(
                        'badge',
                        ev.estado_sync === 'SYNCED'  ? 'badge-success' :
                        ev.estado_sync === 'PENDING' ? 'badge-warning' :
                        ev.estado_sync === 'CONFLICT'? 'badge-danger'  : 'badge-info'
                      )}>
                        {ev.estado_sync}
                      </span>
                    </td>
                    <td className="py-2.5 text-gray-400">{ev.creado_en?.substring(0, 16)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Leyenda */}
        <div className="border-t border-gray-100 pt-4 mt-4">
          <p className="text-xs text-gray-400 mb-2 font-semibold uppercase tracking-wider">Tipos de eventos</p>
          <div className="flex flex-wrap gap-3">
            {Object.entries(EVENT_LABELS).map(([type, label]) => (
              <span key={type} className="flex items-center gap-1 text-xs text-gray-500">
                <span className="w-2 h-2 rounded-full" style={{ background: EVENT_COLORS[type] || '#94A3B8' }} />
                {label}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
