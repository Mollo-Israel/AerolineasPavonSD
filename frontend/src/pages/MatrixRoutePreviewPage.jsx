import { useLocation, useNavigate, Link } from 'react-router-dom'
import { ArrowRight, Plane, AlertTriangle, ArrowLeft } from 'lucide-react'

export default function MatrixRoutePreviewPage() {
  const { state } = useLocation()
  const navigate = useNavigate()

  if (!state?.route) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-16 text-center">
        <Plane className="w-12 h-12 mx-auto mb-4 text-gray-300" />
        <p className="text-gray-500">No hay datos de ruta para mostrar.</p>
        <Link to="/" className="mt-4 inline-block btn-outline">Volver al inicio</Link>
      </div>
    )
  }

  const { route, seatClass, passengers, departureDate } = state

  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 py-8">
      {/* Breadcrumb */}
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-2 text-sm text-navy-500 hover:text-navy-700 mb-6"
      >
        <ArrowLeft className="w-4 h-4" />
        Volver a resultados
      </button>

      {/* Banner de advertencia */}
      <div className="mb-6 px-4 py-3 rounded-xl bg-amber-50 border border-amber-300 text-amber-800 flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 flex-shrink-0 mt-0.5" />
        <div>
          <p className="font-semibold">Ruta algorítmica – no reservable con vuelos reales</p>
          <p className="text-sm mt-1">
            Esta ruta fue calculada a partir de matrices de costos y tiempos.
            Uno o más tramos no tienen vuelos reales disponibles en la base de datos
            para la fecha seleccionada.
          </p>
        </div>
      </div>

      <div className="card p-6">
        <h1 className="text-xl font-display font-bold text-navy-800 mb-1">
          Ruta algorítmica: {route.sequence?.[0]} → {route.sequence?.[route.sequence.length - 1]}
        </h1>
        <p className="text-sm text-gray-500 mb-4">
          {route.stops === 0 ? 'Directo' : `${route.stops} escala${route.stops > 1 ? 's' : ''}`}
          {' · '}Clase: {seatClass}
          {' · '}{passengers} pasajero(s)
          {departureDate && ` · ${departureDate}`}
        </p>

        {/* Secuencia */}
        <div className="flex items-center gap-2 flex-wrap mb-6 p-3 bg-gray-50 rounded-xl">
          {route.sequence?.map((iata, i) => (
            <span key={i} className="flex items-center gap-2">
              <span className="font-bold text-navy-700">{iata}</span>
              {i < route.sequence.length - 1 && (
                <ArrowRight className="w-4 h-4 text-gray-400" />
              )}
            </span>
          ))}
        </div>

        {/* Tramos */}
        <div className="space-y-3 mb-6">
          <h2 className="text-sm font-semibold text-gray-600 uppercase tracking-wide">Tramos</h2>
          {route.legs?.map((leg, i) => (
            <div
              key={i}
              className={`flex items-center justify-between p-3 rounded-xl border ${
                leg.bookable ? 'border-green-200 bg-green-50' : 'border-amber-200 bg-amber-50'
              }`}
            >
              <div className="flex items-center gap-3">
                <Plane className={`w-4 h-4 ${leg.bookable ? 'text-green-600' : 'text-amber-500'}`} />
                <div>
                  <div className="font-medium text-navy-700">
                    {leg.origin} → {leg.destination}
                  </div>
                  {leg.flight_number && (
                    <div className="text-xs text-green-600">{leg.flight_number}</div>
                  )}
                  {!leg.bookable && (
                    <div className="text-xs text-amber-600">Sin vuelo real disponible</div>
                  )}
                </div>
              </div>
              <div className="text-right text-sm">
                <div className="font-semibold text-navy-700">${leg.cost?.toLocaleString()}</div>
                <div className="text-gray-500">{leg.time_min} h</div>
              </div>
            </div>
          ))}
        </div>

        {/* Totales */}
        <div className="flex justify-between items-center p-4 bg-navy-50 rounded-xl">
          <div>
            <div className="text-sm text-gray-500">Costo total matricial</div>
            <div className="text-2xl font-display font-bold text-navy-800">
              ${route.total_cost?.toLocaleString()}
            </div>
          </div>
          <div className="text-right">
            <div className="text-sm text-gray-500">Tiempo estimado</div>
            <div className="text-lg font-semibold text-navy-700">{route.total_time} h</div>
          </div>
        </div>

        <p className="mt-4 text-xs text-gray-400 text-center">
          Los costos y tiempos mostrados son estimaciones basadas en matrices CSV.
          Para reservar, busca vuelos reales con fechas disponibles.
        </p>
      </div>

      <div className="mt-4 text-center">
        <Link to="/" className="btn-outline inline-flex items-center gap-2">
          <Plane className="w-4 h-4" />
          Buscar vuelos reales
        </Link>
      </div>
    </div>
  )
}
