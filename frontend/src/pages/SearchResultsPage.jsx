import { useState, useEffect } from 'react'
import { useSearchParams, useNavigate, Link } from 'react-router-dom'
import { Plane, Clock, ArrowRight, Filter, RotateCcw, AlertCircle, ChevronDown, AlertTriangle } from 'lucide-react'
import { flightsApi, syncApi } from '../services/api'
import { formatTime, formatDate, formatDuration, formatPrice, getFlightStatusLabel, getFlightStatusColor, getSeatClassLabel } from '../utils/formatters'
import clsx from 'clsx'

export default function SearchResultsPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()

  const origin = searchParams.get('origin') || ''
  const destination = searchParams.get('destination') || ''
  const departureDate = searchParams.get('departure_date') || ''
  const passengers = searchParams.get('passengers') || '1'
  const seatClass = searchParams.get('seat_class') || 'ECONOMY'

  const [results, setResults] = useState([])
  const [routes, setRoutes] = useState([])
  const [matrixRoutes, setMatrixRoutes] = useState(null)
  const [loading, setLoading] = useState(true)
  const [matrixLoading, setMatrixLoading] = useState(false)
  const [error, setError] = useState(null)
  const [activeTab, setActiveTab] = useState('direct')
  const [sortBy, setSortBy] = useState('departure')
  const [serviceStatus, setServiceStatus] = useState(null)

  useEffect(() => {
    fetchResults()
    if (origin && destination) {
      syncApi.serviceCheck(origin, destination).then(setServiceStatus).catch(() => {})
    }
  }, [origin, destination, departureDate, passengers, seatClass])

  useEffect(() => {
    if (activeTab === 'matrix' && matrixRoutes === null && origin && destination) {
      fetchMatrixRoutes()
    }
  }, [activeTab])

  async function fetchResults() {
    setLoading(true)
    setError(null)
    try {
      const [directRes, routesRes] = await Promise.allSettled([
        flightsApi.search({ origin, destination, departure_date: departureDate, passengers, seat_class: seatClass }),
        flightsApi.routes({ origin, destination, departure_date: departureDate, passengers, seat_class: seatClass, criteria: 'price' }),
      ])

      if (directRes.status === 'fulfilled') {
        setResults(directRes.value.vuelos || [])
      }
      if (routesRes.status === 'fulfilled') {
        setRoutes(routesRes.value.rutas || [])
      }
      if (directRes.status === 'rejected') {
        setError(directRes.reason?.message || 'Error al buscar vuelos')
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function fetchMatrixRoutes() {
    setMatrixLoading(true)
    try {
      const res = await flightsApi.matrixRoutes({
        origin, destination,
        departure_date: departureDate,
        passengers,
        seat_class: seatClass,
        criteria: 'price',
      })
      setMatrixRoutes(res)
    } catch (e) {
      setMatrixRoutes({ error: e.message })
    } finally {
      setMatrixLoading(false)
    }
  }

  const sorted = [...results].sort((a, b) => {
    if (sortBy === 'price') return (a.precios[seatClass.toLowerCase()] || 999999) - (b.precios[seatClass.toLowerCase()] || 999999)
    if (sortBy === 'duration') return (a.duracion_minutos || 0) - (b.duracion_minutos || 0)
    return new Date(a.salida) - new Date(b.salida)
  })

  const classKey = seatClass.toLowerCase()

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
      {/* Banner de disponibilidad */}
      {serviceStatus && serviceStatus.modo !== 'NORMAL' && (
        <div className={`mb-4 px-4 py-3 rounded-xl text-sm font-medium flex items-center gap-3 ${
          serviceStatus.disponible
            ? 'bg-amber-50 border border-amber-200 text-amber-800'
            : 'bg-red-50 border border-red-200 text-red-800'
        }`}>
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span>{serviceStatus.mensaje_usuario}</span>
        </div>
      )}

      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-sm text-gray-500 mb-6">
        <Link to="/" className="hover:text-navy-600 transition-colors">Inicio</Link>
        <span>›</span>
        <span className="text-navy-700 font-medium">
          {origin} → {destination}
        </span>
      </div>

      {/* Header de búsqueda */}
      <div className="card p-4 mb-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 text-navy-700 font-display font-bold text-xl">
              <span>{origin}</span>
              <Plane className="w-5 h-5 text-gold-400 rotate-45" />
              <span>{destination}</span>
            </div>
            <span className="text-gray-400">|</span>
            <span className="text-gray-600 text-sm">{formatDate(departureDate)}</span>
            <span className="text-gray-400">|</span>
            <span className="text-gray-600 text-sm">{passengers} pasajero(s)</span>
            <span className="text-gray-400">|</span>
            <span className="text-gray-600 text-sm">{getSeatClassLabel(seatClass)}</span>
          </div>
          <Link
            to="/"
            className="flex items-center gap-2 text-sm text-navy-500 hover:text-navy-700
                       font-medium transition-colors"
          >
            <RotateCcw className="w-4 h-4" />
            Nueva búsqueda
          </Link>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 mb-6 border-b border-gray-200">
        <button
          onClick={() => setActiveTab('direct')}
          className={clsx(
            'px-5 py-3 text-sm font-medium border-b-2 transition-colors',
            activeTab === 'direct'
              ? 'border-navy-600 text-navy-700'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          )}
        >
          Vuelos directos ({results.length})
        </button>
        <button
          onClick={() => setActiveTab('routes')}
          className={clsx(
            'px-5 py-3 text-sm font-medium border-b-2 transition-colors',
            activeTab === 'routes'
              ? 'border-navy-600 text-navy-700'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          )}
        >
          Rutas con escalas ({routes.length})
        </button>
        <button
          onClick={() => setActiveTab('matrix')}
          className={clsx(
            'px-5 py-3 text-sm font-medium border-b-2 transition-colors',
            activeTab === 'matrix'
              ? 'border-gold-500 text-gold-700'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          )}
        >
          Rutas por matriz
        </button>
      </div>

      {/* Ordenamiento */}
      {activeTab === 'direct' && results.length > 0 && (
        <div className="flex items-center gap-3 mb-4">
          <span className="text-sm text-gray-500">Ordenar por:</span>
          {[
            { key: 'departure', label: 'Hora de salida' },
            { key: 'price', label: 'Precio' },
            { key: 'duration', label: 'Duración' },
          ].map(opt => (
            <button
              key={opt.key}
              onClick={() => setSortBy(opt.key)}
              className={clsx(
                'px-3 py-1.5 rounded-lg text-sm font-medium transition-all',
                sortBy === opt.key
                  ? 'bg-navy-500 text-white'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="flex flex-col items-center justify-center py-20 gap-4">
          <div className="relative">
            <div className="w-16 h-16 border-4 border-navy-100 border-t-navy-500 rounded-full animate-spin" />
            <Plane className="absolute inset-0 m-auto w-6 h-6 text-navy-500" />
          </div>
          <p className="text-gray-500">Buscando los mejores vuelos para ti...</p>
        </div>
      )}

      {/* Error */}
      {!loading && error && (
        <div className="flex flex-col items-center justify-center py-16 gap-4">
          <AlertCircle className="w-12 h-12 text-red-400" />
          <p className="text-gray-600 font-medium">{error}</p>
          <button onClick={fetchResults} className="btn-secondary">Reintentar</button>
        </div>
      )}

      {/* Sin resultados */}
      {!loading && !error && activeTab === 'direct' && sorted.length === 0 && (
        <div className="flex flex-col items-center justify-center py-16 gap-4 text-center">
          <Plane className="w-16 h-16 text-gray-300" />
          <h3 className="text-xl font-semibold text-gray-600">No encontramos vuelos directos</h3>
          <p className="text-gray-400 max-w-md">
            No hay vuelos directos disponibles para esta ruta en la fecha seleccionada.
            Prueba con otra fecha o revisa las rutas con escalas.
          </p>
          <button onClick={() => setActiveTab('routes')} className="btn-outline">
            Ver rutas con escalas
          </button>
        </div>
      )}

      {/* VUELOS DIRECTOS */}
      {!loading && !error && activeTab === 'direct' && (
        <div className="space-y-4">
          {sorted.map(flight => (
            <FlightCard
              key={flight.id}
              flight={flight}
              seatClass={seatClass}
              passengers={parseInt(passengers)}
              classKey={classKey}
            />
          ))}
        </div>
      )}

      {/* RUTAS CON ESCALAS */}
      {!loading && !error && activeTab === 'routes' && (
        <div className="space-y-4">
          {routes.length === 0 && (
            <div className="text-center py-16 text-gray-400">
              <Plane className="w-12 h-12 mx-auto mb-3 opacity-40" />
              <p>No se encontraron rutas con escalas para esta búsqueda.</p>
            </div>
          )}
          {routes.map((route, i) => (
            <RouteCard key={i} route={route} seatClass={seatClass} passengers={parseInt(passengers)} />
          ))}
        </div>
      )}

      {/* RUTAS POR MATRIZ */}
      {activeTab === 'matrix' && (
        <div>
          <div className="mb-4 px-4 py-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">
            <strong>Rutas calculadas por matriz algorítmica.</strong>{' '}
            Los costos y tiempos provienen de las matrices CSV cargadas, no de vuelos reales en base de datos.
            Si el tramo existe como vuelo real, podrás continuar a la reserva.
          </div>

          {matrixLoading && (
            <div className="flex flex-col items-center justify-center py-16 gap-3">
              <div className="w-10 h-10 border-4 border-gold-200 border-t-gold-500 rounded-full animate-spin" />
              <p className="text-gray-500 text-sm">Calculando rutas desde matrices...</p>
            </div>
          )}

          {!matrixLoading && matrixRoutes?.error && (
            <div className="text-center py-12 text-red-500">
              <AlertCircle className="w-10 h-10 mx-auto mb-2" />
              <p>{matrixRoutes.error}</p>
              {matrixRoutes.error.includes('Matrices no cargadas') && (
                <p className="text-sm text-gray-500 mt-2">
                  Ejecuta: <code className="bg-gray-100 px-1 rounded">python scripts/load_route_matrices.py --dir ./matrices</code>
                </p>
              )}
            </div>
          )}

          {!matrixLoading && matrixRoutes && !matrixRoutes.error && (
            <MatrixResultsPanel
              matrixRoutes={matrixRoutes}
              seatClass={seatClass}
              passengers={parseInt(passengers)}
              departureDate={departureDate}
            />
          )}
        </div>
      )}
    </div>
  )
}

function FlightCard({ flight, seatClass, passengers, classKey }) {
  const navigate = useNavigate()
  const available = flight.disponibilidad?.[classKey]?.disponibles ?? 0
  const total = flight.disponibilidad?.[classKey]?.total ?? 1
  const price = flight.precios?.[classKey]
  const occupancy = Math.round(100 * (total - available) / total)

  if (!price) return null

  return (
    <div className="card-hover overflow-hidden">
      <div className="p-5">
        <div className="flex flex-col lg:flex-row lg:items-center gap-4">
          {/* Info de vuelo */}
          <div className="flex-1">
            <div className="flex items-start gap-4">
              {/* Aerolínea / número */}
              <div className="w-10 h-10 bg-navy-100 rounded-xl flex items-center justify-center shrink-0">
                <Plane className="w-5 h-5 text-navy-600" />
              </div>

              <div className="flex-1">
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-bold text-navy-700">{flight.numero_vuelo}</span>
                  <span className={getFlightStatusColor(flight.estado)}>
                    {getFlightStatusLabel(flight.estado)}
                  </span>
                </div>

                {/* Ruta con tiempos */}
                <div className="flex items-center gap-3">
                  <div className="text-center">
                    <div className="text-2xl font-display font-bold text-navy-800">
                      {formatTime(flight.salida)}
                    </div>
                    <div className="text-xs text-gray-500">{flight.origen.iata}</div>
                    <div className="text-xs text-gray-400">{flight.origen.ciudad}</div>
                  </div>

                  <div className="flex-1 flex flex-col items-center gap-1">
                    <div className="text-xs text-gray-400">
                      {formatDuration(flight.duracion_minutos)}
                    </div>
                    <div className="relative w-full">
                      <div className="h-px bg-gray-200 w-full" />
                      <Plane className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2
                                       w-3.5 h-3.5 text-gold-400 rotate-45" />
                    </div>
                    <div className="text-xs text-green-600 font-medium">Directo</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-display font-bold text-navy-800">
                      {formatTime(flight.llegada)}
                    </div>
                    <div className="text-xs text-gray-500">{flight.destino.iata}</div>
                    <div className="text-xs text-gray-400">{flight.destino.ciudad}</div>
                  </div>
                </div>

                <div className="flex items-center gap-3 mt-2 text-xs text-gray-500">
                  <span>{formatDate(flight.salida, 'dd MMM yyyy')}</span>
                  {flight.aeronave && <span>• {flight.aeronave}</span>}
                </div>
              </div>
            </div>
          </div>

          {/* Disponibilidad */}
          <div className="lg:w-48 flex flex-col items-center gap-2">
            <div className="text-sm text-gray-500">Disponibles</div>
            <div className="flex items-center gap-1.5">
              {[...Array(Math.min(7, total))].map((_, i) => (
                <div
                  key={i}
                  className={clsx(
                    'w-4 h-6 rounded-sm',
                    i < Math.min(7, available)
                      ? 'bg-green-400'
                      : 'bg-gray-200'
                  )}
                />
              ))}
              {total > 7 && <span className="text-xs text-gray-500">+{total - 7}</span>}
            </div>
            <span className="text-xs text-gray-500">
              {available} de {total} asientos
            </span>
            <div className="w-full bg-gray-100 rounded-full h-1.5">
              <div
                className="bg-gold-400 h-1.5 rounded-full transition-all"
                style={{ width: `${occupancy}%` }}
              />
            </div>
            <span className="text-xs text-gray-400">{occupancy}% ocupado</span>
          </div>

          {/* Precio y CTA */}
          <div className="lg:w-44 flex flex-col items-center gap-3 lg:border-l lg:border-gray-100 lg:pl-4">
            <div className="text-center">
              <div className="text-xs text-gray-400">Precio por persona</div>
              <div className="text-3xl font-display font-bold text-navy-700">
                {formatPrice(price)}
              </div>
              {passengers > 1 && (
                <div className="text-xs text-gray-500">
                  Total: {formatPrice(price * passengers)}
                </div>
              )}
            </div>
            <button
              onClick={() => navigate(`/reservar/${flight.id}?class=${seatClass}&passengers=${passengers}`)}
              disabled={available < passengers}
              className={clsx(
                'w-full py-3 rounded-xl font-semibold text-sm transition-all',
                available >= passengers
                  ? 'btn-primary'
                  : 'bg-gray-100 text-gray-400 cursor-not-allowed'
              )}
            >
              {available >= passengers ? 'Seleccionar' : 'Sin disponibilidad'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

function MatrixResultsPanel({ matrixRoutes, seatClass, passengers, departureDate }) {
  const [matrixTab, setMatrixTab] = useState('best')

  const noCostRoutes = !matrixRoutes.rutas_por_costo?.length
  const noTimeRoutes = !matrixRoutes.rutas_por_tiempo?.length
  const noBest = !matrixRoutes.mejor_por_costo && !matrixRoutes.mejor_por_tiempo

  if (noBest && noCostRoutes && noTimeRoutes) {
    return (
      <div className="text-center py-16 text-gray-400">
        <Plane className="w-12 h-12 mx-auto mb-3 opacity-40" />
        <p>{matrixRoutes.mensaje || 'No se encontraron rutas en las matrices.'}</p>
      </div>
    )
  }

  const props = { seatClass, passengers, departureDate }

  return (
    <div>
      {/* Sub-tabs */}
      <div className="flex gap-1 mb-4 border-b border-amber-200">
        {[
          { key: 'best', label: 'Mejores rutas' },
          { key: 'cost', label: `Por costo (${matrixRoutes.total_rutas_costo ?? matrixRoutes.rutas_por_costo?.length ?? 0})` },
          { key: 'time', label: `Por tiempo (${matrixRoutes.total_rutas_tiempo ?? matrixRoutes.rutas_por_tiempo?.length ?? 0})` },
        ].map(opt => (
          <button
            key={opt.key}
            onClick={() => setMatrixTab(opt.key)}
            className={clsx(
              'px-4 py-2 text-sm font-medium border-b-2 transition-colors',
              matrixTab === opt.key
                ? 'border-amber-500 text-amber-700'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            )}
          >
            {opt.label}
          </button>
        ))}
      </div>

      {/* Mejores rutas (Dijkstra) */}
      {matrixTab === 'best' && (
        <div className="space-y-6">
          {matrixRoutes.mejor_por_costo && (
            <div>
              <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-navy-500 inline-block" />
                Mejor ruta por costo – Dijkstra
              </h3>
              <MatrixRouteCard route={matrixRoutes.mejor_por_costo} {...props} highlight="cost" />
            </div>
          )}
          {matrixRoutes.mejor_por_tiempo && (
            <div>
              <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-gold-500 inline-block" />
                Mejor ruta por tiempo – Dijkstra
              </h3>
              <MatrixRouteCard route={matrixRoutes.mejor_por_tiempo} {...props} highlight="time" />
            </div>
          )}
          {!matrixRoutes.mejor_por_costo && !matrixRoutes.mejor_por_tiempo && (
            <p className="text-gray-400 text-center py-8">No se encontraron rutas óptimas.</p>
          )}
        </div>
      )}

      {/* Todas las rutas por costo */}
      {matrixTab === 'cost' && (
        <div className="space-y-4">
          {matrixRoutes.truncated_cost && (
            <div className="px-3 py-2 rounded-lg bg-amber-50 border border-amber-200 text-amber-700 text-xs">
              Mostrando las primeras {matrixRoutes.rutas_por_costo.length} de{' '}
              {matrixRoutes.total_rutas_costo} rutas encontradas, ordenadas por costo ascendente.
            </div>
          )}
          {noCostRoutes ? (
            <p className="text-gray-400 text-center py-8">No se encontraron rutas por costo.</p>
          ) : (
            matrixRoutes.rutas_por_costo.map((route, i) => (
              <MatrixRouteCard key={i} route={route} {...props} highlight="cost" />
            ))
          )}
        </div>
      )}

      {/* Todas las rutas por tiempo */}
      {matrixTab === 'time' && (
        <div className="space-y-4">
          {matrixRoutes.truncated_time && (
            <div className="px-3 py-2 rounded-lg bg-amber-50 border border-amber-200 text-amber-700 text-xs">
              Mostrando las primeras {matrixRoutes.rutas_por_tiempo.length} de{' '}
              {matrixRoutes.total_rutas_tiempo} rutas encontradas, ordenadas por tiempo ascendente.
            </div>
          )}
          {noTimeRoutes ? (
            <p className="text-gray-400 text-center py-8">No se encontraron rutas por tiempo.</p>
          ) : (
            matrixRoutes.rutas_por_tiempo.map((route, i) => (
              <MatrixRouteCard key={i} route={route} {...props} highlight="time" />
            ))
          )}
        </div>
      )}
    </div>
  )
}

function MatrixRouteCard({ route, seatClass, passengers, departureDate, highlight = 'cost' }) {
  const navigate = useNavigate()
  const [expanded, setExpanded] = useState(false)
  const stopsLabel = route.stops === 0 ? 'Directo' : `${route.stops} escala${route.stops > 1 ? 's' : ''}`

  // Explicit null check: 0 is a valid value but should not appear for cost/time in practice.
  // After backend fix, missing metrics are null, not 0.
  const hasCost = route.total_cost != null && route.cost_available !== false
  const hasTime = route.total_time != null && route.time_available !== false

  const bookingStatus = route.booking_status || (route.bookable ? 'fully_bookable' : 'preview_only')

  function handleContinue() {
    if (bookingStatus === 'fully_bookable' || bookingStatus === 'partial') {
      const firstBookableLeg = route.legs.find(l => l.flight_id)
      if (firstBookableLeg) {
        navigate(`/reservar/${firstBookableLeg.flight_id}?class=${seatClass}&passengers=${passengers}`)
        return
      }
    }
    navigate('/ruta-preview', {
      state: { route, seatClass, passengers, departureDate }
    })
  }

  return (
    <div className="card-hover overflow-hidden border border-amber-100">
      <div className="p-5">
        <div className="flex flex-col lg:flex-row lg:items-start gap-4">
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-2">
              <span className="badge badge-info">{stopsLabel}</span>
              {bookingStatus === 'fully_bookable' && (
                <span className="px-2 py-0.5 text-xs rounded-full bg-green-100 text-green-700 font-medium">
                  Reservable completo
                </span>
              )}
              {bookingStatus === 'partial' && (
                <span className="px-2 py-0.5 text-xs rounded-full bg-blue-100 text-blue-700 font-medium">
                  Reservable parcial
                </span>
              )}
              {(bookingStatus === 'preview_only' || !bookingStatus) && (
                <span className="px-2 py-0.5 text-xs rounded-full bg-amber-100 text-amber-700 font-medium">
                  Solo vista previa
                </span>
              )}
            </div>

            {/* Secuencia de aeropuertos */}
            <div className="flex items-center gap-1 flex-wrap mb-3">
              {route.sequence.map((iata, i) => (
                <span key={i} className="flex items-center gap-1">
                  <span className="font-bold text-navy-700 text-sm">{iata}</span>
                  {i < route.sequence.length - 1 && (
                    <ArrowRight className="w-3 h-3 text-gray-400" />
                  )}
                </span>
              ))}
            </div>

            {/* Métricas: costo y tiempo siempre visibles */}
            <div className="flex items-center gap-4 text-sm mb-2">
              <div className={clsx(
                'flex items-center gap-1',
                highlight === 'cost' ? 'text-navy-700 font-semibold' : 'text-gray-500'
              )}>
                <span className="text-xs text-gray-400">Costo:</span>
                {hasCost
                  ? <span>${route.total_cost.toLocaleString()}</span>
                  : <span className="text-gray-400 italic text-xs">no disponible</span>
                }
              </div>
              <span className="text-gray-300">|</span>
              <div className={clsx(
                'flex items-center gap-1',
                highlight === 'time' ? 'text-navy-700 font-semibold' : 'text-gray-500'
              )}>
                <Clock className="w-3 h-3 text-gray-400" />
                <span className="text-xs text-gray-400">Tiempo:</span>
                {hasTime
                  ? <span>{route.total_time} h</span>
                  : <span className="text-gray-400 italic text-xs">no disponible</span>
                }
              </div>
            </div>

            <button
              onClick={() => setExpanded(!expanded)}
              className="flex items-center gap-1 text-xs text-navy-500 hover:text-navy-700"
            >
              <ChevronDown className={clsx('w-3.5 h-3.5 transition-transform', expanded && 'rotate-180')} />
              {expanded ? 'Menos detalles' : 'Ver tramos'}
            </button>

            {expanded && (
              <div className="mt-3 space-y-1.5 pl-4 border-l-2 border-gold-200">
                {route.legs.map((leg, i) => (
                  <div key={i} className="text-sm text-gray-600 flex flex-wrap items-center gap-2">
                    <span className="font-medium text-navy-600">{leg.origin} → {leg.destination}</span>
                    {leg.cost != null && (
                      <>
                        <span className="text-gray-300">·</span>
                        <span>${leg.cost.toLocaleString()}</span>
                      </>
                    )}
                    {leg.time_min != null && (
                      <>
                        <span className="text-gray-300">·</span>
                        <span>{leg.time_min} h</span>
                      </>
                    )}
                    {leg.flight_number && (
                      <>
                        <span className="text-gray-300">·</span>
                        <span className="text-green-600 text-xs">{leg.flight_number}</span>
                      </>
                    )}
                    {leg.bookable === false && (
                      <span className="text-amber-500 text-xs">sin vuelo real</span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="lg:w-44 flex flex-col items-center gap-2 lg:border-l lg:border-gray-100 lg:pl-4">
            {highlight === 'cost' && hasCost && (
              <>
                <div className="text-xs text-gray-400">Mejor costo</div>
                <div className="text-2xl font-display font-bold text-navy-700">
                  ${route.total_cost.toLocaleString()}
                </div>
              </>
            )}
            {highlight === 'time' && hasTime && (
              <>
                <div className="text-xs text-gray-400">Mejor tiempo</div>
                <div className="text-2xl font-display font-bold text-navy-700 flex items-center gap-1">
                  <Clock className="w-5 h-5 text-gold-400" />
                  {route.total_time} h
                </div>
              </>
            )}
            {highlight === 'cost' && !hasCost && hasTime && (
              <>
                <div className="text-xs text-gray-400">Tiempo</div>
                <div className="text-2xl font-display font-bold text-navy-700">
                  {route.total_time} h
                </div>
              </>
            )}
            <button
              onClick={handleContinue}
              className={clsx(
                'w-full py-2.5 rounded-xl font-semibold text-sm transition-all',
                bookingStatus === 'fully_bookable' ? 'btn-primary' :
                bookingStatus === 'partial' ? 'btn-primary' : 'btn-outline'
              )}
            >
              {bookingStatus === 'fully_bookable' ? 'Reservar'
                : bookingStatus === 'partial' ? 'Reservar (parcial)'
                : 'Ver detalle'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

function RouteCard({ route, seatClass, passengers }) {
  const navigate = useNavigate()
  const [expanded, setExpanded] = useState(false)

  return (
    <div className="card-hover overflow-hidden">
      <div className="p-5">
        <div className="flex flex-col lg:flex-row lg:items-center gap-4">
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-3">
              <span className="badge badge-info">
                {route.escalas === 0 ? 'Directo' : `${route.escalas} escala${route.escalas > 1 ? 's' : ''}`}
              </span>
              <span className="text-sm text-gray-500">
                {formatDuration(route.duracion_total_minutos)} en total
              </span>
            </div>

            <div className="flex items-center gap-2">
              {route.vuelos.map((v, i) => (
                <div key={i} className="flex items-center gap-2">
                  <div className="text-center">
                    <div className="font-bold text-navy-700">{v.origen}</div>
                    <div className="text-xs text-gray-400">{formatTime(v.salida)}</div>
                  </div>
                  <div className="flex items-center gap-1">
                    <div className="h-px w-8 bg-gray-300" />
                    <Plane className="w-3 h-3 text-gold-400 rotate-45" />
                    <div className="h-px w-8 bg-gray-300" />
                  </div>
                  {i === route.vuelos.length - 1 && (
                    <div className="text-center">
                      <div className="font-bold text-navy-700">{v.destino}</div>
                      <div className="text-xs text-gray-400">{formatTime(v.llegada)}</div>
                    </div>
                  )}
                </div>
              ))}
            </div>

            <button
              onClick={() => setExpanded(!expanded)}
              className="mt-2 flex items-center gap-1 text-xs text-navy-500 hover:text-navy-700"
            >
              <ChevronDown className={clsx('w-3.5 h-3.5 transition-transform', expanded && 'rotate-180')} />
              {expanded ? 'Menos detalles' : 'Ver detalles de tramos'}
            </button>

            {expanded && (
              <div className="mt-3 space-y-2 pl-4 border-l-2 border-gold-200">
                {route.vuelos.map((v, i) => (
                  <div key={i} className="text-sm text-gray-600">
                    <span className="font-medium text-navy-600">{v.numero_vuelo}</span>
                    {' · '}
                    {v.origen} → {v.destino}
                    {' · '}
                    {formatTime(v.salida)} – {formatTime(v.llegada)}
                    {' · '}
                    {formatDuration(v.duracion_minutos)}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="lg:w-44 flex flex-col items-center gap-3 lg:border-l lg:border-gray-100 lg:pl-4">
            <div className="text-center">
              <div className="text-xs text-gray-400">Precio total</div>
              <div className="text-3xl font-display font-bold text-navy-700">
                {formatPrice(route.precio_total * passengers)}
              </div>
              {passengers > 1 && (
                <div className="text-xs text-gray-500">{formatPrice(route.precio_total)} / persona</div>
              )}
            </div>
            <button
              onClick={() => navigate(`/reservar/${route.vuelos[0].id}?class=${seatClass}&passengers=${passengers}`)}
              className="w-full btn-primary py-3 text-sm"
            >
              Seleccionar
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
