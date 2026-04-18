import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  BarChart, Bar, PieChart, Pie, Cell, LineChart, Line,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, AreaChart, Area
} from 'recharts'
import { adminApi, loaderApi } from '../services/api'
import { formatPrice, formatDate } from '../utils/formatters'
import {
  Plane, Users, DollarSign, Activity, RefreshCw, Upload,
  CheckCircle, Database, BarChart2, MapPin, ChevronDown, ChevronUp,
  AlertTriangle, XCircle, TrendingDown, Armchair, RotateCcw
} from 'lucide-react'
import toast from 'react-hot-toast'

const COLORS = ['#1E3A5F', '#C9A84C', '#10B981', '#EF4444', '#8B5CF6', '#F59E0B', '#3B82F6', '#EC4899']

const STATUS_COLORS = {
  SCHEDULED: '#3B82F6', BOARDING: '#F59E0B', DEPARTED: '#8B5CF6',
  IN_FLIGHT: '#6366F1', LANDED: '#10B981', ARRIVED: '#059669',
  DELAYED: '#EF4444', CANCELLED: '#9CA3AF'
}
const STATUS_LABELS = {
  SCHEDULED: 'Programado', BOARDING: 'Abordando', DEPARTED: 'Despegó',
  IN_FLIGHT: 'En vuelo', LANDED: 'Aterrizó', ARRIVED: 'Llegó',
  DELAYED: 'Retrasado', CANCELLED: 'Cancelado'
}

export default function AdminDashboard() {
  const [data, setData] = useState(null)
  const [datasetData, setDatasetData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadingDataset, setLoadingDataset] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState(null)
  const [refreshing, setRefreshing] = useState(false)
  const [showDataset, setShowDataset] = useState(false)

  useEffect(() => { loadDashboard() }, [])

  async function loadDashboard() {
    setLoading(true)
    try {
      const d = await adminApi.globalDashboard()
      setData(d)
    } catch (e) {
      toast.error('Error cargando dashboard')
    } finally {
      setLoading(false)
    }
  }

  async function loadDatasetMetrics() {
    if (datasetData) { setShowDataset(v => !v); return }
    setLoadingDataset(true)
    setShowDataset(true)
    try {
      const m = await adminApi.datasetMetrics()
      setDatasetData(m)
    } catch (e) {
      toast.error('Error cargando métricas del dataset')
      setShowDataset(false)
    } finally {
      setLoadingDataset(false)
    }
  }

  async function handleRefresh() {
    setRefreshing(true)
    setDatasetData(null)
    await loadDashboard()
    setRefreshing(false)
    toast.success('Dashboard actualizado')
  }

  async function handleCsvUpload(e) {
    const file = e.target.files[0]
    if (!file) return
    setUploading(true)
    setUploadResult(null)
    try {
      const result = await loaderApi.uploadCsv(file)
      setUploadResult(result)
      toast.success(`Carga completada: ${result.insertados?.toLocaleString()} vuelos insertados`)
      loadDashboard()
      setDatasetData(null)
    } catch (err) {
      toast.error(err.message || 'Error en la carga')
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="flex flex-col items-center gap-4">
          <div className="w-12 h-12 border-4 border-navy-100 border-t-navy-500 rounded-full animate-spin" />
          <p className="text-gray-500">Cargando dashboard...</p>
        </div>
      </div>
    )
  }

  // ── Preparar datos para gráficos ──────────────────────────────
  const flightsByStatus = Object.entries(data?.vuelos?.por_estado || {}).map(([k, v]) => ({
    estado: STATUS_LABELS[k] || k,
    vuelos: v,
    color: STATUS_COLORS[k] || '#94A3B8',
  }))

  const revenueByClass = Object.entries(data?.ingresos?.por_clase || {}).map(([k, v]) => ({
    clase: k === 'ECONOMY' ? 'Económica' : k === 'BUSINESS' ? 'Business' : 'Primera',
    ingresos: v.ingresos,
    cantidad: v.cantidad,
  }))

  const topFlights   = data?.top_vuelos || []
  const topRutas     = data?.top_rutas || []
  const topAeronaves = data?.top_aeronaves?.slice(0, 5) || []
  const vuelosFecha  = data?.vuelos_por_fecha || []
  const ventasFecha  = data?.ventas_por_fecha || []

  // Dataset
  const monthlyData  = (datasetData?.por_mes || []).map(m => ({ mes: m.mes, vuelos: m.vuelos }))
  const aircraftData = (datasetData?.por_aeronave || []).slice(0, 8).map(a => ({
    aeronave: (a.modelo || a.matricula || '').length > 14
      ? (a.modelo || a.matricula).substring(0, 14) + '…'
      : (a.modelo || a.matricula),
    vuelos: a.vuelos,
  }))

  const totalAsientos  = data?.asientos?.total || 0
  const vendidos       = data?.asientos?.vendidos || 0
  const reservados     = data?.asientos?.reservados || 0
  const disponibles    = data?.asientos?.disponibles || 0

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">

      {/* ── Header ─────────────────────────────────────────────── */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="section-title">Dashboard Global</h1>
          <p className="text-gray-500 mt-1">Vista general del sistema de reservas · {new Date().toLocaleDateString('es', { dateStyle: 'long' })}</p>
        </div>
        <div className="flex items-center gap-3">
          <label className="btn-outline cursor-pointer flex items-center gap-2 text-sm py-2">
            <Upload className="w-4 h-4" />
            {uploading ? 'Cargando...' : 'Cargar CSV'}
            <input type="file" accept=".csv" className="hidden" onChange={handleCsvUpload} disabled={uploading} />
          </label>
          <button onClick={handleRefresh} disabled={refreshing} className="btn-secondary flex items-center gap-2 text-sm py-2">
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            Actualizar
          </button>
        </div>
      </div>

      {/* ── Estado de nodos ─────────────────────────────────────── */}
      {data?.nodos && (
        <div className="flex flex-wrap gap-2 mb-4">
          {[
            { label: 'Nodo 1 · PostgreSQL Principal', ok: data.nodos.nodo1_postgresql_principal?.online },
            { label: 'Nodo 2 · PostgreSQL Réplica',  ok: data.nodos.nodo2_postgresql_replica?.online },
            { label: 'Nodo 3 · MongoDB Eventos',     ok: data.nodos.nodo3_mongodb_eventos?.online },
          ].map(n => (
            <span key={n.label} className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium ${
              n.ok ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
            }`}>
              <span className={`w-1.5 h-1.5 rounded-full ${n.ok ? 'bg-green-500' : 'bg-red-500'}`} />
              {n.label}: {n.ok ? 'En línea' : 'OFFLINE'}
            </span>
          ))}
        </div>
      )}

      {/* ── Resultado CSV ───────────────────────────────────────── */}
      {uploadResult && (
        <div className="card p-4 mb-6 border-l-4 border-green-400 animate-slide-up">
          <div className="flex items-center gap-2 mb-2">
            <CheckCircle className="w-5 h-5 text-green-600" />
            <span className="font-semibold text-green-800">Dataset cargado correctamente</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            {[
              ['Insertados', uploadResult.insertados?.toLocaleString()],
              ['Ya existían', uploadResult.actualizados?.toLocaleString()],
              ['Errores', uploadResult.errores],
              ['Archivo', uploadResult.archivo],
            ].map(([k, v]) => (
              <div key={k}><span className="text-gray-500">{k}: </span><span className="font-medium">{v}</span></div>
            ))}
          </div>
          {uploadResult.detalle_errores?.length > 0 && (
            <details className="mt-2">
              <summary className="text-xs text-red-600 cursor-pointer">Ver errores ({uploadResult.errores})</summary>
              <div className="mt-1 text-xs text-red-500 space-y-0.5 max-h-20 overflow-y-auto">
                {uploadResult.detalle_errores.map((e, i) => <p key={i}>{e}</p>)}
              </div>
            </details>
          )}
        </div>
      )}

      {/* ── KPIs Fila 1: Vuelos y Asientos ─────────────────────── */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
        {[
          { label: 'Total Vuelos', value: data?.vuelos?.total?.toLocaleString() || '0',
            sub: `${data?.vuelos?.por_estado?.SCHEDULED || 0} programados`, icon: Plane, color: 'bg-blue-50 text-blue-600' },
          { label: 'Boletos Activos', value: data?.boletos?.activos?.toLocaleString() || '0',
            sub: `${data?.boletos?.total || 0} total emitidos`, icon: Users, color: 'bg-green-50 text-green-600' },
          { label: 'Ingresos Totales', value: formatPrice(data?.ingresos?.total || 0),
            sub: 'Boletos vendidos', icon: DollarSign, color: 'bg-gold-50 text-gold-600' },
          { label: 'Ocupación Promedio', value: `${data?.ocupacion?.promedio_porcentaje || 0}%`,
            sub: `${data?.ocupacion?.total_vuelos || 0} vuelos`, icon: Activity, color: 'bg-purple-50 text-purple-600' },
        ].map(kpi => (
          <div key={kpi.label} className="card p-5">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-sm text-gray-500">{kpi.label}</p>
                <p className="text-2xl font-display font-bold text-navy-800 mt-1">{kpi.value}</p>
                <p className="text-xs text-gray-400 mt-1">{kpi.sub}</p>
              </div>
              <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${kpi.color}`}>
                <kpi.icon className="w-5 h-5" />
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* ── KPIs Fila 2: Asientos y Alertas ─────────────────────── */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <div className="card p-4">
          <p className="text-xs text-gray-500 mb-2">Asientos</p>
          {totalAsientos > 0 ? (
            <>
              <div className="w-full bg-gray-100 rounded-full h-2 mb-2">
                <div
                  className="bg-navy-500 h-2 rounded-full"
                  style={{ width: `${Math.min(100, (vendidos / totalAsientos) * 100)}%` }}
                />
              </div>
              <div className="grid grid-cols-3 gap-1 text-center text-xs">
                <div><p className="text-gray-400">Vendidos</p><p className="font-bold text-navy-700">{vendidos.toLocaleString()}</p></div>
                <div><p className="text-gray-400">Reservados</p><p className="font-bold text-gold-600">{reservados.toLocaleString()}</p></div>
                <div><p className="text-gray-400">Disponibles</p><p className="font-bold text-green-600">{disponibles.toLocaleString()}</p></div>
              </div>
            </>
          ) : <p className="text-gray-400 text-xs">Sin datos de asientos</p>}
        </div>

        <div className="card p-4">
          <div className="flex items-center gap-2 mb-1">
            <AlertTriangle className="w-4 h-4 text-yellow-500" />
            <p className="text-xs text-gray-500">Vuelos retrasados</p>
          </div>
          <p className="text-3xl font-bold text-yellow-600">{data?.vuelos?.retrasados || 0}</p>
        </div>

        <div className="card p-4">
          <div className="flex items-center gap-2 mb-1">
            <XCircle className="w-4 h-4 text-red-400" />
            <p className="text-xs text-gray-500">Vuelos cancelados</p>
          </div>
          <p className="text-3xl font-bold text-red-500">{data?.vuelos?.cancelados || 0}</p>
        </div>

        <div className="card p-4">
          <div className="flex items-center gap-2 mb-1">
            <RotateCcw className="w-4 h-4 text-orange-500" />
            <p className="text-xs text-gray-500">Devoluciones pendientes</p>
          </div>
          <p className="text-3xl font-bold text-orange-500">{data?.devoluciones?.pendientes || 0}</p>
          <p className="text-xs text-gray-400 mt-0.5">{data?.devoluciones?.completadas || 0} completadas</p>
        </div>
      </div>

      {/* ── Gráficos principales ─────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        {/* Vuelos por estado */}
        <div className="card p-5">
          <h3 className="font-semibold text-navy-800 mb-4">Vuelos por estado</h3>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={flightsByStatus}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="estado" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip />
              <Bar dataKey="vuelos" name="Vuelos" radius={[3, 3, 0, 0]}>
                {flightsByStatus.map((e, i) => <Cell key={i} fill={e.color} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Ingresos por clase */}
        <div className="card p-5">
          <h3 className="font-semibold text-navy-800 mb-4">Ingresos por clase</h3>
          {revenueByClass.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie data={revenueByClass} dataKey="ingresos" nameKey="clase" cx="50%" cy="50%" outerRadius={80}
                  label={({ clase, percent }) => `${clase}: ${(percent * 100).toFixed(0)}%`}>
                  {revenueByClass.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip formatter={(v) => formatPrice(v)} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex items-center justify-center h-52 text-gray-400 text-sm">Sin datos de ingresos aún</div>
          )}
        </div>
      </div>

      {/* ── Vuelos por fecha y ventas ────────────────────────────── */}
      {(vuelosFecha.length > 0 || ventasFecha.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
          {vuelosFecha.length > 0 && (
            <div className="card p-5">
              <h3 className="font-semibold text-navy-800 mb-4">Vuelos programados (próximos 14 días)</h3>
              <ResponsiveContainer width="100%" height={200}>
                <AreaChart data={vuelosFecha}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis dataKey="fecha" tick={{ fontSize: 9 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="vuelos" name="Vuelos" stroke="#3B82F6" fill="#EFF6FF" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
          {ventasFecha.length > 0 && (
            <div className="card p-5">
              <h3 className="font-semibold text-navy-800 mb-4">Ventas por fecha (últimos 14 días)</h3>
              <ResponsiveContainer width="100%" height={200}>
                <AreaChart data={ventasFecha}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis dataKey="fecha" tick={{ fontSize: 9 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip formatter={(v, n) => n === 'ingresos' ? formatPrice(v) : v} />
                  <Area type="monotone" dataKey="boletos" name="Boletos" stroke="#10B981" fill="#ECFDF5" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}

      {/* ── Top Rutas y Aeronaves ────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        {/* Top rutas */}
        <div className="card p-5">
          <h3 className="font-semibold text-navy-800 mb-4 flex items-center gap-2">
            <MapPin className="w-4 h-4 text-gold-500" /> Rutas más populares
          </h3>
          {topRutas.length === 0 ? (
            <p className="text-gray-400 text-sm text-center py-6">Sin datos de rutas aún</p>
          ) : (
            <div className="space-y-2">
              {topRutas.map((r, i) => (
                <div key={i} className="flex items-center gap-3 p-2 rounded-lg hover:bg-gray-50">
                  <span className="text-xs text-gray-400 w-4 font-mono">{i + 1}</span>
                  <div className="flex-1 font-medium text-sm text-navy-700">
                    {r.origen} <span className="text-gray-400 mx-1">→</span> {r.destino}
                  </div>
                  <span className="text-xs text-gray-500">{(r.boletos || 0).toLocaleString()} boletos</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Top vuelos por ingresos */}
        <div className="card p-5">
          <h3 className="font-semibold text-navy-800 mb-4 flex items-center gap-2">
            <TrendingDown className="w-4 h-4 text-gold-500 rotate-180" /> Top vuelos por ingresos
          </h3>
          {topFlights.length === 0 ? (
            <p className="text-gray-400 text-sm text-center py-6">Sin datos de ingresos aún</p>
          ) : (
            <div className="space-y-2">
              {topFlights.map((f, i) => (
                <div key={i} className="flex items-center gap-3 p-2 rounded-lg hover:bg-gray-50">
                  <span className="text-xs text-gray-400 w-4 font-mono">{i + 1}</span>
                  <span className="font-medium text-sm text-navy-700 w-16">{f.vuelo}</span>
                  <span className="text-xs text-gray-500 flex-1">{f.ruta}</span>
                  <span className="text-xs font-semibold text-navy-700">{formatPrice(f.ingresos)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* ── Verificación del Dataset (colapsible) ───────────────── */}
      <div className="card mb-6 overflow-hidden">
        <button onClick={loadDatasetMetrics}
          className="w-full flex items-center justify-between px-5 py-4 hover:bg-gray-50 transition-colors">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-indigo-50 flex items-center justify-center">
              <Database className="w-4 h-4 text-indigo-600" />
            </div>
            <div className="text-left">
              <h3 className="font-semibold text-navy-800">Verificación del Dataset</h3>
              <p className="text-xs text-gray-400">Métricas completas del CSV cargado</p>
            </div>
          </div>
          {loadingDataset ? (
            <div className="w-5 h-5 border-2 border-navy-200 border-t-navy-500 rounded-full animate-spin" />
          ) : showDataset ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
        </button>

        {showDataset && datasetData && (
          <div className="border-t border-gray-100 p-5 animate-slide-up">
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
              {[
                { label: 'Vuelos totales', value: datasetData.resumen?.total_vuelos?.toLocaleString() },
                { label: 'Orígenes',       value: datasetData.resumen?.origenes_distintos },
                { label: 'Destinos',       value: datasetData.resumen?.destinos_distintos },
                { label: 'Aeronaves',      value: datasetData.resumen?.aeronaves_distintas },
                { label: 'Asientos',       value: datasetData.resumen?.total_asientos?.toLocaleString() },
                { label: 'Ocupación',      value: `${datasetData.resumen?.porcentaje_ocupacion ?? 0}%`, hi: true },
              ].map(k => (
                <div key={k.label} className="bg-gray-50 rounded-lg p-3 text-center">
                  <p className="text-xs text-gray-400 mb-1">{k.label}</p>
                  <p className={`font-bold text-lg ${k.hi ? 'text-indigo-600' : 'text-navy-700'}`}>{k.value ?? '–'}</p>
                </div>
              ))}
            </div>

            {/* Precios por clase */}
            {datasetData.precios && (
              <div className="mb-6">
                <h4 className="text-sm font-semibold text-navy-700 mb-3">Rango de precios por clase</h4>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {[
                    { label: 'Económica', key: 'economy',    color: 'bg-blue-50 border-blue-200' },
                    { label: 'Business',  key: 'business',   color: 'bg-purple-50 border-purple-200' },
                    { label: 'Primera',   key: 'primera_clase', color: 'bg-gold-50 border-gold-200' },
                  ].map(cls => {
                    const p = datasetData.precios[cls.key] || {}
                    return (
                      <div key={cls.key} className={`border rounded-lg p-3 ${cls.color}`}>
                        <p className="text-xs font-semibold text-gray-600 mb-2">{cls.label}</p>
                        <div className="grid grid-cols-3 gap-1 text-center text-xs">
                          <div><p className="text-gray-400">Mín</p><p className="font-medium">{formatPrice(p.min ?? 0)}</p></div>
                          <div><p className="text-gray-400">Prom</p><p className="font-medium text-navy-700">{formatPrice(p.promedio ?? p.avg ?? 0)}</p></div>
                          <div><p className="text-gray-400">Máx</p><p className="font-medium">{formatPrice(p.max ?? 0)}</p></div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}

            {/* Gráficos dataset */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-4">
              {monthlyData.length > 0 && (
                <div>
                  <h4 className="text-sm font-semibold text-navy-700 mb-3">Distribución mensual</h4>
                  <ResponsiveContainer width="100%" height={180}>
                    <BarChart data={monthlyData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                      <XAxis dataKey="mes" tick={{ fontSize: 9 }} />
                      <YAxis tick={{ fontSize: 9 }} />
                      <Tooltip />
                      <Bar dataKey="vuelos" name="Vuelos" fill="#6366F1" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              {aircraftData.length > 0 && (
                <div>
                  <h4 className="text-sm font-semibold text-navy-700 mb-3">Vuelos por aeronave</h4>
                  <ResponsiveContainer width="100%" height={180}>
                    <BarChart data={aircraftData} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                      <XAxis type="number" tick={{ fontSize: 9 }} />
                      <YAxis dataKey="aeronave" type="category" tick={{ fontSize: 9 }} width={85} />
                      <Tooltip />
                      <Bar dataKey="vuelos" name="Vuelos" fill="#C9A84C" radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* Top rutas del dataset */}
            {(datasetData.top_rutas || []).length > 0 && (
              <div className="overflow-x-auto">
                <h4 className="text-sm font-semibold text-navy-700 mb-2">Top rutas más frecuentes</h4>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-gray-100">
                      <th className="text-left py-1.5 text-gray-500 font-medium">#</th>
                      <th className="text-left py-1.5 text-gray-500 font-medium">Ruta</th>
                      <th className="text-right py-1.5 text-gray-500 font-medium">Vuelos</th>
                      <th className="text-right py-1.5 text-gray-500 font-medium">Precio prom.</th>
                    </tr>
                  </thead>
                  <tbody>
                    {datasetData.top_rutas.map((r, i) => (
                      <tr key={i} className="border-b border-gray-50 hover:bg-gray-50">
                        <td className="py-1.5 text-gray-400">{i + 1}</td>
                        <td className="py-1.5 font-medium text-navy-700">{r.origen} → {r.destino}</td>
                        <td className="py-1.5 text-right">{r.frecuencia}</td>
                        <td className="py-1.5 text-right text-gold-700 font-medium">{formatPrice(r.precio_promedio)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {showDataset && loadingDataset && (
          <div className="border-t border-gray-100 flex items-center justify-center py-10">
            <div className="w-8 h-8 border-2 border-navy-200 border-t-navy-500 rounded-full animate-spin" />
          </div>
        )}
      </div>

      {/* ── Estado de nodos ─────────────────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        {[
          { key: 'nodo1_postgresql_principal', label: 'Nodo 1 – PostgreSQL Principal', region: 'Américas' },
          { key: 'nodo2_postgresql_replica',   label: 'Nodo 2 – PostgreSQL Réplica',   region: 'Europa / Asia' },
          { key: 'nodo3_mongodb_eventos',      label: 'Nodo 3 – MongoDB Eventos',      region: 'Global' },
        ].map(node => {
          const nd = data?.nodos?.[node.key]
          const online = nd?.online
          return (
            <div key={node.key} className="card p-4">
              <div className="flex items-center gap-2 mb-1">
                <div className={`w-2.5 h-2.5 rounded-full ${online ? 'bg-green-400 animate-pulse' : 'bg-red-400'}`} />
                <span className="text-sm font-medium text-navy-700">{node.label}</span>
              </div>
              <p className={`text-sm font-semibold ${online ? 'text-green-600' : 'text-red-600'}`}>
                {online ? 'En línea' : 'Desconectado'}
              </p>
              <p className="text-xs text-gray-400 mt-0.5">Región: {node.region}</p>
              {nd?.version && <p className="text-xs text-gray-400 mt-0.5 truncate">{nd.version}</p>}
              {nd?.error && <p className="text-xs text-red-400 mt-0.5">{nd.error}</p>}
            </div>
          )
        })}
      </div>

      {/* ── Eventos distribuidos recientes ──────────────────────── */}
      <div className="card p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-navy-800">Eventos distribuidos recientes</h3>
          <div className="flex items-center gap-2">
            <span className={`badge ${(data?.sincronizacion?.eventos_pendientes_sync || 0) > 0 ? 'badge-warning' : 'badge-success'}`}>
              {data?.sincronizacion?.eventos_pendientes_sync || 0} pendientes
            </span>
            <Link to="/admin/sincronizacion" className="text-xs text-navy-500 hover:text-navy-700">
              Monitor completo →
            </Link>
          </div>
        </div>
        <div className="space-y-2 max-h-56 overflow-y-auto">
          {(data?.sincronizacion?.eventos_recientes || []).length === 0 ? (
            <p className="text-gray-400 text-sm text-center py-4">Sin eventos registrados aún</p>
          ) : (
            data.sincronizacion.eventos_recientes.map((ev, i) => (
              <div key={i} className="flex items-center gap-3 p-2.5 bg-gray-50 rounded-lg text-xs">
                <div className="w-2 h-2 rounded-full bg-gold-400 shrink-0" />
                <span className="font-mono font-medium text-navy-600 truncate w-44">{ev.tipo}</span>
                <span className="text-gray-500 flex-1 truncate">{ev.entidad}/{ev.entidad_id?.substring(0, 8)}</span>
                <span className="font-mono text-gray-400">L:{ev.lamport}</span>
                <span className={`badge ${ev.estado_sync === 'SYNCED' ? 'badge-success' : 'badge-warning'} text-xs`}>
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
