import { useState, useEffect } from 'react'
import { useParams, useSearchParams, useNavigate, Link } from 'react-router-dom'
import { Plane, User, CreditCard, ChevronRight, AlertCircle, Check, AlertTriangle } from 'lucide-react'
import { flightsApi, bookingsApi, syncApi } from '../services/api'
import { formatDateTime, formatDuration, formatPrice, getSeatClassLabel, getFlightStatusLabel } from '../utils/formatters'
import clsx from 'clsx'
import toast from 'react-hot-toast'

const STEPS = [
  { id: 1, label: 'Seleccionar asiento', icon: Plane },
  { id: 2, label: 'Datos del pasajero', icon: User },
  { id: 3, label: 'Confirmación', icon: Check },
]

export default function BookingPage() {
  const { flightId } = useParams()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()

  const seatClass = searchParams.get('class') || 'ECONOMY'
  const passengers = parseInt(searchParams.get('passengers') || '1')

  const [step, setStep] = useState(1)
  const [flight, setFlight] = useState(null)
  const [seats, setSeats] = useState([])
  const [selectedSeat, setSelectedSeat] = useState(null)
  const [passengerData, setPassengerData] = useState({
    document_type: 'DNI',
    document_number: '',
    first_name: '',
    last_name: '',
    email: '',
    phone: '',
    nationality: '',
  })
  const [loading, setLoading] = useState(true)
  const [booking, setBooking] = useState(null)
  const [confirming, setConfirming] = useState(false)
  const [serviceStatus, setServiceStatus] = useState(null)

  useEffect(() => {
    loadFlightData()
    syncApi.serviceCheck().then(setServiceStatus).catch(() => {})
  }, [flightId, seatClass])

  async function loadFlightData() {
    setLoading(true)
    try {
      const [flightData, seatsData] = await Promise.all([
        flightsApi.getById(flightId),
        flightsApi.getSeats(flightId, seatClass),
      ])
      setFlight(flightData)
      setSeats(seatsData.asientos || [])
    } catch (e) {
      toast.error('Error cargando información del vuelo')
    } finally {
      setLoading(false)
    }
  }

  async function handleCreateBooking() {
    if (!selectedSeat) { toast.error('Selecciona un asiento'); return }
    const required = ['document_number', 'first_name', 'last_name', 'email']
    for (const f of required) {
      if (!passengerData[f]?.trim()) {
        toast.error('Completa todos los campos requeridos')
        return
      }
    }
    if (!passengerData.email.includes('@')) {
      toast.error('El correo electrónico no es válido')
      return
    }

    setConfirming(true)
    try {
      const result = await bookingsApi.create({
        flight_id: flightId,
        seat_id: selectedSeat.id,
        seat_class: seatClass,
        passenger: passengerData,
      })
      setBooking(result)
      setStep(3)
    } catch (e) {
      const msg = e.message || ''
      if (msg.includes('409') || msg.toLowerCase().includes('conflicto') || msg.toLowerCase().includes('concurrente')) {
        toast.error(
          '⚠ Conflicto de reserva: otro pasajero reservó este asiento al mismo tiempo. ' +
          'El sistema aplicó la política Lamport y rechazó tu solicitud. Por favor, elige otro asiento.',
          { duration: 7000 }
        )
        // Refrescar asientos para mostrar estado actualizado
        await loadFlightData()
        setSelectedSeat(null)
        setStep(1)
      } else if (msg.includes('timeout') || msg.includes('ECONNABORTED') || msg.includes('504')) {
        toast.error(
          '⏱ La operación tardó demasiado y fue cancelada por seguridad. ' +
          'Tu asiento NO fue reservado. Intenta de nuevo.',
          { duration: 7000 }
        )
      } else if (msg.includes('503') || msg.includes('no disponible') || msg.toLowerCase().includes('nodo')) {
        toast.error(
          '🔴 El sistema de reservas no está disponible momentáneamente. ' +
          'Por favor, intenta de nuevo en unos minutos.',
          { duration: 8000 }
        )
      } else {
        toast.error(msg || 'Error al crear la reserva. Intenta de nuevo.')
      }
    } finally {
      setConfirming(false)
    }
  }

  async function handleConfirmPurchase() {
    if (!booking) return
    setConfirming(true)
    try {
      const result = await bookingsApi.confirm(booking.codigo_reserva)
      toast.success('¡Compra confirmada! Tu boleto ha sido emitido.')
      navigate(`/confirmacion/${result.numero_boleto}`)
    } catch (e) {
      const msg = e.message || ''
      if (msg.includes('410') || msg.toLowerCase().includes('expirad')) {
        toast.error(
          '⌛ Tu reserva expiró (tenías 15 minutos para confirmar). ' +
          'El asiento fue liberado. Por favor, inicia una nueva reserva.',
          { duration: 8000 }
        )
        navigate(-1)
      } else if (msg.includes('409')) {
        toast.error(
          '⚠ Esta reserva no se puede confirmar porque ya no está en estado pendiente.',
          { duration: 6000 }
        )
      } else {
        toast.error(msg || 'Error al confirmar la compra. Intenta de nuevo.')
      }
    } finally {
      setConfirming(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="flex flex-col items-center gap-4">
          <div className="w-12 h-12 border-4 border-navy-100 border-t-navy-500 rounded-full animate-spin" />
          <p className="text-gray-500">Cargando información del vuelo...</p>
        </div>
      </div>
    )
  }

  if (!flight) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-4">
        <AlertCircle className="w-12 h-12 text-red-400" />
        <p className="text-gray-600">Vuelo no encontrado</p>
        <Link to="/" className="btn-secondary">Volver al inicio</Link>
      </div>
    )
  }

  const price = flight.precios?.[seatClass.toLowerCase()] || 0

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8">
      {/* Banner de disponibilidad del servicio */}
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
        <Link to="/" className="hover:text-navy-600">Inicio</Link>
        <span>›</span>
        <span
          className="hover:text-navy-600 cursor-pointer"
          onClick={() => navigate(-1)}
        >
          Resultados
        </span>
        <span>›</span>
        <span className="text-navy-700 font-medium">Reservar</span>
      </div>

      {/* Stepper */}
      <div className="flex items-center justify-center gap-0 mb-8">
        {STEPS.map((s, i) => (
          <div key={s.id} className="flex items-center">
            <div className={clsx(
              'flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-all',
              step === s.id ? 'bg-navy-500 text-white shadow-md' :
              step > s.id ? 'bg-green-100 text-green-700' :
              'bg-gray-100 text-gray-400'
            )}>
              {step > s.id ? <Check className="w-4 h-4" /> : <s.icon className="w-4 h-4" />}
              <span className="hidden sm:block">{s.label}</span>
            </div>
            {i < STEPS.length - 1 && (
              <ChevronRight className="w-4 h-4 text-gray-300 mx-1" />
            )}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Panel principal */}
        <div className="lg:col-span-2 space-y-6">
          {/* PASO 1: MAPA DE ASIENTOS */}
          {step === 1 && (
            <div className="card p-6 animate-slide-up">
              <h2 className="text-xl font-semibold text-navy-800 mb-4">
                Selecciona tu asiento
              </h2>
              <p className="text-sm text-gray-500 mb-4">
                Clase: <span className="font-medium text-navy-600">{getSeatClassLabel(seatClass)}</span>
                {' · '}
                {seats.filter(s => s.estado === 'AVAILABLE').length} asientos disponibles
              </p>

              {/* Leyenda */}
              <div className="flex flex-wrap gap-3 mb-5 text-xs">
                {[
                  { color: 'bg-green-100 border-green-400', label: 'Disponible' },
                  { color: 'bg-gold-100 border-gold-400', label: 'Seleccionado' },
                  { color: 'bg-yellow-100 border-yellow-400', label: 'Reservado' },
                  { color: 'bg-gray-200 border-gray-300', label: 'Ocupado' },
                ].map(item => (
                  <div key={item.label} className="flex items-center gap-1.5">
                    <div className={`w-5 h-5 rounded border ${item.color}`} />
                    <span className="text-gray-600">{item.label}</span>
                  </div>
                ))}
              </div>

              {/* Avión */}
              <div className="flex flex-col items-center">
                {/* Cabina del avión */}
                <div className="w-full max-w-sm bg-gray-50 rounded-3xl p-4 border border-gray-200">
                  {/* Nariz */}
                  <div className="flex justify-center mb-3">
                    <Plane className="w-8 h-8 text-navy-300 rotate-0" />
                  </div>

                  {/* Letras de columnas */}
                  <div className="flex justify-center gap-1 mb-2 px-8">
                    <div className="w-5" />
                    {['A','B','C','D','E','F'].map(col => (
                      <div key={col} className="w-7 text-center text-xs font-bold text-gray-400">
                        {col}
                      </div>
                    ))}
                  </div>

                  {/* Filas de asientos */}
                  <div className="space-y-1 overflow-y-auto max-h-80 pr-1">
                    {_groupByRow(seats).map(({ row, rowSeats }) => (
                      <div key={row} className="flex items-center justify-center gap-1">
                        <div className="w-5 text-center text-xs text-gray-400 shrink-0">{row}</div>
                        {['A','B','C','D','E','F'].map(col => {
                          const seat = rowSeats.find(s => s.numero.endsWith(col))
                          if (!seat) return <div key={col} className="w-7 h-6" />
                          const isSelected = selectedSeat?.id === seat.id
                          const isAvailable = seat.estado === 'AVAILABLE'

                          return (
                            <button
                              key={col}
                              onClick={() => isAvailable && setSelectedSeat(seat)}
                              disabled={!isAvailable}
                              className={clsx(
                                'w-7 h-6 rounded text-xs border transition-all font-medium',
                                isSelected ? 'bg-gold-300 border-gold-500 text-navy-800 scale-110 shadow-sm' :
                                seat.estado === 'AVAILABLE' ? 'seat-available' :
                                seat.estado === 'RESERVED' ? 'seat-reserved' :
                                'seat-sold'
                              )}
                              title={`Asiento ${seat.numero}`}
                            >
                              {col === 'C' && <span className="sr-only">{row}</span>}
                            </button>
                          )
                        })}
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {selectedSeat && (
                <div className="mt-4 p-3 bg-gold-50 border border-gold-200 rounded-xl flex items-center gap-3">
                  <Check className="w-5 h-5 text-gold-600" />
                  <span className="text-sm font-medium text-gold-800">
                    Asiento <strong>{selectedSeat.numero}</strong> seleccionado
                  </span>
                </div>
              )}

              <button
                onClick={() => { if (!selectedSeat) toast.error('Selecciona un asiento'); else setStep(2) }}
                className="btn-primary w-full mt-5"
              >
                Continuar con datos del pasajero
              </button>
            </div>
          )}

          {/* PASO 2: DATOS DEL PASAJERO */}
          {step === 2 && (
            <div className="card p-6 animate-slide-up">
              <h2 className="text-xl font-semibold text-navy-800 mb-5">
                Datos del pasajero
              </h2>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="sm:col-span-2 grid grid-cols-3 gap-2">
                  <div>
                    <label className="label">Tipo doc.</label>
                    <select
                      value={passengerData.document_type}
                      onChange={e => setPassengerData(p => ({ ...p, document_type: e.target.value }))}
                      className="input-field"
                    >
                      <option value="DNI">DNI</option>
                      <option value="PASAPORTE">Pasaporte</option>
                      <option value="CI">Cédula</option>
                    </select>
                  </div>
                  <div className="col-span-2">
                    <label className="label">Número de documento *</label>
                    <input
                      type="text"
                      placeholder="Ej: V-12345678"
                      value={passengerData.document_number}
                      onChange={e => setPassengerData(p => ({ ...p, document_number: e.target.value }))}
                      className="input-field"
                    />
                  </div>
                </div>

                <div>
                  <label className="label">Nombres *</label>
                  <input
                    type="text"
                    placeholder="Juan Carlos"
                    value={passengerData.first_name}
                    onChange={e => setPassengerData(p => ({ ...p, first_name: e.target.value }))}
                    className="input-field"
                  />
                </div>

                <div>
                  <label className="label">Apellidos *</label>
                  <input
                    type="text"
                    placeholder="García López"
                    value={passengerData.last_name}
                    onChange={e => setPassengerData(p => ({ ...p, last_name: e.target.value }))}
                    className="input-field"
                  />
                </div>

                <div className="sm:col-span-2">
                  <label className="label">Correo electrónico *</label>
                  <input
                    type="email"
                    placeholder="juan@ejemplo.com"
                    value={passengerData.email}
                    onChange={e => setPassengerData(p => ({ ...p, email: e.target.value }))}
                    className="input-field"
                  />
                </div>

                <div>
                  <label className="label">Teléfono</label>
                  <input
                    type="tel"
                    placeholder="+58 412 000 0000"
                    value={passengerData.phone}
                    onChange={e => setPassengerData(p => ({ ...p, phone: e.target.value }))}
                    className="input-field"
                  />
                </div>

                <div>
                  <label className="label">Nacionalidad</label>
                  <input
                    type="text"
                    placeholder="Venezolana"
                    value={passengerData.nationality}
                    onChange={e => setPassengerData(p => ({ ...p, nationality: e.target.value }))}
                    className="input-field"
                  />
                </div>
              </div>

              <div className="flex gap-3 mt-6">
                <button onClick={() => setStep(1)} className="btn-outline flex-1">
                  Atrás
                </button>
                <button
                  onClick={handleCreateBooking}
                  disabled={confirming}
                  className="btn-primary flex-1 flex items-center justify-center gap-2"
                >
                  {confirming ? (
                    <><div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" /> Procesando...</>
                  ) : (
                    <>Revisar reserva</>
                  )}
                </button>
              </div>
            </div>
          )}

          {/* PASO 3: CONFIRMACIÓN */}
          {step === 3 && booking && (
            <div className="card p-6 animate-slide-up">
              <div className="flex items-center gap-3 mb-5">
                <div className="w-10 h-10 bg-green-100 rounded-xl flex items-center justify-center">
                  <Check className="w-5 h-5 text-green-600" />
                </div>
                <div>
                  <h2 className="text-xl font-semibold text-navy-800">Reserva creada</h2>
                  <p className="text-sm text-gray-500">Revisa los detalles antes de confirmar el pago</p>
                </div>
              </div>

              <div className="bg-navy-50 rounded-xl p-4 mb-4">
                <div className="flex justify-between items-center mb-3">
                  <span className="text-sm text-gray-500">Código de reserva</span>
                  <span className="font-display font-bold text-xl text-navy-700 tracking-widest">
                    {booking.codigo_reserva}
                  </span>
                </div>
                <div className="text-xs text-amber-600 bg-amber-50 border border-amber-200 rounded-lg p-2">
                  ⏱ Esta reserva expira en 15 minutos. Confirma tu pago para asegurar tu asiento.
                </div>
              </div>

              <div className="space-y-2 text-sm mb-5">
                {[
                  ['Asiento', booking.asiento],
                  ['Clase', getSeatClassLabel(seatClass)],
                  ['Pasajero', `${passengerData.first_name} ${passengerData.last_name}`],
                  ['Documento', `${passengerData.document_type}: ${passengerData.document_number}`],
                  ['Email', passengerData.email],
                ].map(([label, value]) => (
                  <div key={label} className="flex justify-between">
                    <span className="text-gray-500">{label}</span>
                    <span className="font-medium text-navy-700">{value}</span>
                  </div>
                ))}
              </div>

              {/* Metadatos distribuidos */}
              <div className="bg-navy-800 rounded-xl p-3 mb-5 text-xs text-gray-400 font-mono">
                <p className="text-gold-400 text-xs font-sans font-semibold mb-1">
                  Metadatos de sincronización distribuida
                </p>
                <p>Lamport: {booking.lamport_timestamp}</p>
                <p>Vector Clock: {JSON.stringify(booking.vector_clock)}</p>
                <p>Nodo origen: 1 (PostgreSQL Principal)</p>
              </div>

              <div className="border-t border-gray-100 pt-4">
                <div className="flex justify-between items-center mb-4">
                  <span className="text-gray-600">Total a pagar</span>
                  <span className="text-2xl font-display font-bold text-navy-700">
                    {formatPrice(booking.precio)}
                  </span>
                </div>

                <div className="flex gap-3">
                  <button
                    onClick={() => { bookingsApi.cancel(booking.codigo_reserva); navigate('/') }}
                    className="btn-outline flex-1 text-sm"
                  >
                    Cancelar
                  </button>
                  <button
                    onClick={handleConfirmPurchase}
                    disabled={confirming}
                    className="btn-primary flex-1 flex items-center justify-center gap-2"
                  >
                    {confirming ? (
                      <><div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" /> Procesando pago...</>
                    ) : (
                      <><CreditCard className="w-4 h-4" /> Confirmar y pagar</>
                    )}
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Panel lateral: resumen del vuelo */}
        <div className="space-y-4">
          <div className="card p-5 sticky top-24">
            <h3 className="font-semibold text-navy-800 mb-4">Resumen del vuelo</h3>

            <div className="flex items-center gap-3 mb-4">
              <div className="w-8 h-8 bg-navy-100 rounded-lg flex items-center justify-center">
                <Plane className="w-4 h-4 text-navy-600" />
              </div>
              <div>
                <p className="font-bold text-navy-700">{flight.numero_vuelo}</p>
                <p className="text-xs text-gray-500">{flight.aeronave}</p>
              </div>
            </div>

            <div className="flex items-center gap-3 mb-4">
              <div className="text-center flex-1">
                <div className="text-xl font-display font-bold text-navy-800">
                  {flight.origen?.iata}
                </div>
                <div className="text-xs text-gray-500 mt-0.5">{flight.origen?.ciudad}</div>
              </div>
              <div className="flex flex-col items-center gap-1">
                <div className="text-xs text-gray-400">
                  {formatDuration(flight.duracion_minutos)}
                </div>
                <div className="flex items-center gap-1">
                  <div className="h-px w-10 bg-gray-200" />
                  <Plane className="w-3 h-3 text-gold-400 rotate-45" />
                  <div className="h-px w-10 bg-gray-200" />
                </div>
                <div className="text-xs text-green-600">Directo</div>
              </div>
              <div className="text-center flex-1">
                <div className="text-xl font-display font-bold text-navy-800">
                  {flight.destino?.iata}
                </div>
                <div className="text-xs text-gray-500 mt-0.5">{flight.destino?.ciudad}</div>
              </div>
            </div>

            <div className="space-y-1.5 text-sm text-gray-600 mb-4">
              <div className="flex justify-between">
                <span>Salida</span>
                <span className="font-medium">{formatDateTime(flight.salida)}</span>
              </div>
              <div className="flex justify-between">
                <span>Llegada</span>
                <span className="font-medium">{formatDateTime(flight.llegada)}</span>
              </div>
              <div className="flex justify-between">
                <span>Clase</span>
                <span className="font-medium">{getSeatClassLabel(seatClass)}</span>
              </div>
              {selectedSeat && (
                <div className="flex justify-between">
                  <span>Asiento</span>
                  <span className="font-bold text-gold-600">{selectedSeat.numero}</span>
                </div>
              )}
            </div>

            <div className="border-t border-gray-100 pt-4">
              <div className="flex justify-between items-center">
                <span className="text-gray-600">Precio</span>
                <span className="text-2xl font-display font-bold text-navy-700">
                  {formatPrice(price)}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function _groupByRow(seats) {
  const rows = {}
  for (const seat of seats) {
    const row = seat.numero.replace(/[A-F]/gi, '')
    if (!rows[row]) rows[row] = []
    rows[row].push(seat)
  }
  return Object.entries(rows)
    .sort(([a], [b]) => parseInt(a) - parseInt(b))
    .map(([row, rowSeats]) => ({ row, rowSeats }))
}
