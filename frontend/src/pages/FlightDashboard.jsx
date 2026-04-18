import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import { adminApi } from '../services/api'
import { flightsApi } from '../services/api'
import { formatDateTime, formatPrice, getFlightStatusLabel, getFlightStatusColor } from '../utils/formatters'
import { Plane, ArrowLeft, RefreshCw } from 'lucide-react'
import toast from 'react-hot-toast'

const STATUS_OPTIONS = ['SCHEDULED', 'BOARDING', 'DEPARTED', 'IN_FLIGHT', 'LANDED', 'ARRIVED', 'DELAYED', 'CANCELLED']

export default function FlightDashboard() {
  const { flightId } = useParams()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [updatingStatus, setUpdatingStatus] = useState(false)

  useEffect(() => { loadData() }, [flightId])

  async function loadData() {
    setLoading(true)
    try {
      const d = await adminApi.flightDashboard(flightId)
      setData(d)
    } catch (e) {
      toast.error('Error cargando datos del vuelo')
    } finally {
      setLoading(false)
    }
  }

  async function handleStatusChange(newStatus) {
    setUpdatingStatus(true)
    try {
      await flightsApi.updateStatus(flightId, newStatus)
      toast.success(`Estado actualizado a ${getFlightStatusLabel(newStatus)}`)
      loadData()
    } catch (e) {
      toast.error(e.message)
    } finally {
      setUpdatingStatus(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="w-10 h-10 border-4 border-navy-100 border-t-navy-500 rounded-full animate-spin" />
      </div>
    )
  }

  if (!data) return null

  const { vuelo, asientos, ingresos, precios, timeline_reservas, eventos_distribuidos } = data

  // Datos para el mapa de asientos
  const seatPieData = Object.entries(asientos.por_clase || {}).flatMap(([cls, estados]) =>
    Object.entries(estados).map(([estado, count]) => ({
      name: `${cls} - ${estado}`,
      value: count,
    }))
  )

  const SEAT_COLORS = { SOLD: '#1E3A5F', RESERVED: '#C9A84C', AVAILABLE: '#10B981', BLOCKED: '#EF4444' }

  const seatSummaryData = [
    { name: 'Disponibles', value: asientos.disponibles, color: '#10B981' },
    { name: 'Vendidos', value: asientos.vendidos, color: '#1E3A5F' },
  ]

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
      <div className="flex items-center gap-3 mb-6">
        <Link to="/admin" className="p-2 rounded-lg hover:bg-gray-100 transition-colors">
          <ArrowLeft className="w-5 h-5 text-gray-600" />
        </Link>
        <div className="flex-1">
          <div className="flex items-center gap-3">
            <h1 className="section-title">Vuelo {vuelo.numero}</h1>
            <span className={getFlightStatusColor(vuelo.estado)}>
              {getFlightStatusLabel(vuelo.estado)}
            </span>
          </div>
          <p className="text-gray-500 text-sm">
            {vuelo.origen} → {vuelo.destino} · {vuelo.ciudad_origen} → {vuelo.ciudad_destino}
          </p>
        </div>
        <button onClick={loadData} className="btn-outline p-2">
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {[
          { label: 'Total asientos', value: asientos.total, color: 'bg-blue-50 text-blue-600' },
          { label: 'Vendidos', value: asientos.vendidos, color: 'bg-navy-50 text-navy-600' },
          { label: 'Disponibles', value: asientos.disponibles, color: 'bg-green-50 text-green-600' },
          { label: '% Ocupación', value: `${asientos.porcentaje_ocupacion}%`, color: 'bg-gold-50 text-gold-600' },
        ].map(k => (
          <div key={k.label} className="card p-4">
            <p className="text-xs text-gray-500 mb-1">{k.label}</p>
            <p className={`text-2xl font-display font-bold ${k.color}`}>{k.value}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
        {/* Ocupación visual */}
        <div className="card p-5">
          <h3 className="font-semibold text-navy-800 mb-4">Ocupación del vuelo</h3>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie
                data={seatSummaryData}
                cx="50%" cy="50%"
                innerRadius={60}
                outerRadius={90}
                dataKey="value"
                label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(0)}%`}
              >
                {seatSummaryData.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
          <div className="text-center">
            <span className="text-3xl font-bold text-navy-700">{asientos.porcentaje_ocupacion}%</span>
            <p className="text-xs text-gray-400">Ocupación total</p>
          </div>
        </div>

        {/* Datos del vuelo */}
        <div className="card p-5">
          <h3 className="font-semibold text-navy-800 mb-4">Información del vuelo</h3>
          <div className="space-y-3 text-sm">
            {[
              ['Número de vuelo', vuelo.numero],
              ['Ruta', `${vuelo.origen} → ${vuelo.destino}`],
              ['Salida', formatDateTime(vuelo.salida)],
              ['Llegada', formatDateTime(vuelo.llegada)],
              ['Duración', `${vuelo.duracion_minutos || 0} min`],
              ['Aeronave', vuelo.aeronave || 'N/A'],
              ['Lamport', vuelo.lamport_timestamp],
            ].map(([k, v]) => (
              <div key={k} className="flex justify-between items-center">
                <span className="text-gray-500">{k}</span>
                <span className="font-medium text-navy-700 text-right max-w-[60%]">{v}</span>
              </div>
            ))}
          </div>

          {/* Precios */}
          <div className="border-t border-gray-100 pt-3 mt-3">
            <p className="text-xs font-semibold text-gray-500 mb-2 uppercase tracking-wider">Precios</p>
            <div className="space-y-1 text-sm">
              {precios.economy > 0 && <div className="flex justify-between"><span>Económica</span><span className="font-medium">{formatPrice(precios.economy)}</span></div>}
              {precios.business > 0 && <div className="flex justify-between"><span>Business</span><span className="font-medium">{formatPrice(precios.business)}</span></div>}
              {precios.first > 0 && <div className="flex justify-between"><span>Primera</span><span className="font-medium">{formatPrice(precios.first)}</span></div>}
            </div>
          </div>
        </div>

        {/* Ingresos + Cambio de estado */}
        <div className="space-y-4">
          <div className="card p-5">
            <h3 className="font-semibold text-navy-800 mb-3">Ingresos del vuelo</h3>
            <div className="text-3xl font-display font-bold text-navy-700 mb-1">
              {formatPrice(ingresos.total)}
            </div>
            <p className="text-sm text-gray-500">{ingresos.boletos_vendidos} boletos vendidos</p>
          </div>

          <div className="card p-5">
            <h3 className="font-semibold text-navy-800 mb-3">Cambiar estado</h3>
            <div className="grid grid-cols-2 gap-2">
              {STATUS_OPTIONS.map(s => (
                <button
                  key={s}
                  onClick={() => handleStatusChange(s)}
                  disabled={updatingStatus || vuelo.estado === s}
                  className={`py-1.5 px-2 rounded-lg text-xs font-medium transition-all ${
                    vuelo.estado === s
                      ? 'bg-navy-500 text-white'
                      : 'bg-gray-100 text-gray-600 hover:bg-navy-50 hover:text-navy-700'
                  }`}
                >
                  {getFlightStatusLabel(s)}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Timeline de reservas */}
      {timeline_reservas.length > 0 && (
        <div className="card p-5 mb-6">
          <h3 className="font-semibold text-navy-800 mb-4">Timeline de reservas por hora</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={timeline_reservas}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="hora" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="reservas" name="Reservas" fill="#1E3A5F" radius={[4,4,0,0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Eventos distribuidos */}
      <div className="card p-5">
        <h3 className="font-semibold text-navy-800 mb-4">Eventos distribuidos de este vuelo</h3>
        <div className="space-y-2 max-h-60 overflow-y-auto">
          {eventos_distribuidos.length === 0 ? (
            <p className="text-gray-400 text-sm text-center py-4">Sin eventos registrados para este vuelo</p>
          ) : (
            eventos_distribuidos.map((ev, i) => (
              <div key={i} className="flex items-center gap-3 p-2.5 bg-gray-50 rounded-lg text-xs">
                <div className="w-2 h-2 rounded-full bg-gold-400 shrink-0" />
                <span className="font-mono font-medium text-navy-600">{ev.tipo}</span>
                <span className="text-gray-400 font-mono">L:{ev.lamport}</span>
                <span className="text-gray-400 flex-1 truncate">{ev.creado_en?.substring(0,16)}</span>
                <span className={`badge ${ev.estado_sync === 'SYNCED' ? 'badge-success' : 'badge-warning'}`}>
                  {ev.estado_sync}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
