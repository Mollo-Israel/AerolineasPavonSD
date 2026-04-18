import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Plane, Search, MapPin, Calendar, Users, Star, Shield, Clock, Zap, AlertTriangle } from 'lucide-react'
import { airportsApi, syncApi } from '../services/api'
import toast from 'react-hot-toast'

const FEATURES = [
  { icon: Shield, title: 'Reservas Seguras', desc: 'Sistema distribuido con sincronización en tiempo real' },
  { icon: Zap, title: 'Confirmación Inmediata', desc: 'Tu boleto en segundos con tecnología de punta' },
  { icon: Clock, title: 'Soporte 24/7', desc: 'Disponible siempre que lo necesites' },
  { icon: Star, title: 'Mejor Precio', desc: 'Rutas óptimas por precio o tiempo de vuelo' },
]

export default function HomePage() {
  const navigate = useNavigate()
  const [form, setForm] = useState({
    origin: '',
    destination: '',
    departure_date: '',
    passengers: 1,
    seat_class: 'ECONOMY',
    trip_type: 'one_way',
  })
  const [originSuggestions, setOriginSuggestions] = useState([])
  const [destSuggestions, setDestSuggestions] = useState([])
  const [loading, setLoading] = useState(false)
  const [serviceStatus, setServiceStatus] = useState(null)

  const today = new Date().toISOString().split('T')[0]

  useEffect(() => {
    syncApi.serviceCheck().then(setServiceStatus).catch(() => {})
  }, [])

  const handleOriginSearch = async (val) => {
    setForm(f => ({ ...f, origin: val }))
    if (val.length < 2) { setOriginSuggestions([]); return }
    try {
      const airports = await airportsApi.search(val)
      setOriginSuggestions(airports.slice(0, 6))
    } catch { setOriginSuggestions([]) }
  }

  const handleDestSearch = async (val) => {
    setForm(f => ({ ...f, destination: val }))
    if (val.length < 2) { setDestSuggestions([]); return }
    try {
      const airports = await airportsApi.search(val)
      setDestSuggestions(airports.slice(0, 6))
    } catch { setDestSuggestions([]) }
  }

  const handleSearch = (e) => {
    e.preventDefault()
    if (!form.origin || !form.destination || !form.departure_date) {
      toast.error('Por favor completa todos los campos de búsqueda')
      return
    }
    setLoading(true)
    const params = new URLSearchParams({
      origin: form.origin.toUpperCase().slice(0, 3),
      destination: form.destination.toUpperCase().slice(0, 3),
      departure_date: form.departure_date,
      passengers: form.passengers,
      seat_class: form.seat_class,
    })
    navigate(`/vuelos?${params.toString()}`)
  }

  return (
    <div className="min-h-screen">
      {/* ─── HERO ─────────────────────────────── */}
      <section
        className="relative min-h-[600px] flex items-center bg-hero-gradient overflow-hidden"
        style={{
          backgroundImage: `
            linear-gradient(135deg, #0A1628 0%, #1E3A5F 60%, #0F2038 100%),
            url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.03'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")
          `,
        }}
      >
        {/* Decorativo */}
        <div className="absolute top-20 right-10 opacity-10">
          <Plane className="w-64 h-64 text-white rotate-45" />
        </div>

        <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 py-16 w-full">
          <div className="text-center mb-10">
            <div className="inline-flex items-center gap-2 bg-white/10 backdrop-blur-sm
                           border border-white/20 rounded-full px-4 py-1.5 mb-6">
              <Plane className="w-4 h-4 text-gold-400" />
              <span className="text-gold-400 text-sm font-medium">
                Sistema Distribuido de Reservas Aéreas
              </span>
            </div>
            <h1 className="font-display font-extrabold text-4xl md:text-6xl text-white mb-4 text-balance">
              Tu próxima aventura
              <br />
              <span className="text-transparent bg-clip-text bg-gold-gradient">
                comienza aquí
              </span>
            </h1>
            <p className="text-gray-300 text-lg md:text-xl max-w-2xl mx-auto">
              Reserva tus vuelos de forma fácil, segura y con los mejores precios.
              Destinos nacionales e internacionales al alcance de tu mano.
            </p>
          </div>

          {/* ─── BUSCADOR ─────────────────────── */}
          <div className="max-w-4xl mx-auto">
            <div className="card p-6 shadow-2xl">
              {/* Selector de tipo de viaje */}
              <div className="flex gap-3 mb-5">
                {['one_way', 'round_trip'].map(type => (
                  <button
                    key={type}
                    onClick={() => setForm(f => ({ ...f, trip_type: type }))}
                    className={`px-4 py-1.5 rounded-full text-sm font-medium transition-all ${
                      form.trip_type === type
                        ? 'bg-navy-500 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    {type === 'one_way' ? 'Solo ida' : 'Ida y vuelta'}
                  </button>
                ))}
              </div>

              <form onSubmit={handleSearch}>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
                  {/* Origen */}
                  <div className="relative">
                    <label className="label">
                      <MapPin className="w-3.5 h-3.5 inline mr-1 text-navy-500" />
                      Origen
                    </label>
                    <input
                      type="text"
                      placeholder="Ciudad o código IATA"
                      value={form.origin}
                      onChange={e => handleOriginSearch(e.target.value)}
                      className="input-field uppercase"
                      maxLength={3}
                    />
                    {originSuggestions.length > 0 && (
                      <div className="absolute top-full left-0 right-0 z-50 bg-white rounded-xl
                                     shadow-xl border border-gray-100 mt-1 overflow-hidden">
                        {originSuggestions.map(a => (
                          <button
                            key={a.iata}
                            type="button"
                            onClick={() => {
                              setForm(f => ({ ...f, origin: a.iata }))
                              setOriginSuggestions([])
                            }}
                            className="w-full text-left px-4 py-2.5 hover:bg-gray-50
                                      flex items-center gap-3 border-b border-gray-50 last:border-0"
                          >
                            <span className="font-bold text-navy-600 w-10">{a.iata}</span>
                            <div>
                              <p className="text-sm font-medium text-gray-800">{a.ciudad}</p>
                              <p className="text-xs text-gray-500">{a.pais}</p>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Destino */}
                  <div className="relative">
                    <label className="label">
                      <MapPin className="w-3.5 h-3.5 inline mr-1 text-navy-500" />
                      Destino
                    </label>
                    <input
                      type="text"
                      placeholder="Ciudad o código IATA"
                      value={form.destination}
                      onChange={e => handleDestSearch(e.target.value)}
                      className="input-field uppercase"
                      maxLength={3}
                    />
                    {destSuggestions.length > 0 && (
                      <div className="absolute top-full left-0 right-0 z-50 bg-white rounded-xl
                                     shadow-xl border border-gray-100 mt-1 overflow-hidden">
                        {destSuggestions.map(a => (
                          <button
                            key={a.iata}
                            type="button"
                            onClick={() => {
                              setForm(f => ({ ...f, destination: a.iata }))
                              setDestSuggestions([])
                            }}
                            className="w-full text-left px-4 py-2.5 hover:bg-gray-50
                                      flex items-center gap-3 border-b border-gray-50 last:border-0"
                          >
                            <span className="font-bold text-navy-600 w-10">{a.iata}</span>
                            <div>
                              <p className="text-sm font-medium text-gray-800">{a.ciudad}</p>
                              <p className="text-xs text-gray-500">{a.pais}</p>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Fecha */}
                  <div>
                    <label className="label">
                      <Calendar className="w-3.5 h-3.5 inline mr-1 text-navy-500" />
                      Fecha de salida
                    </label>
                    <input
                      type="date"
                      min={today}
                      value={form.departure_date}
                      onChange={e => setForm(f => ({ ...f, departure_date: e.target.value }))}
                      className="input-field"
                    />
                  </div>

                  {/* Pasajeros y clase */}
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="label">
                        <Users className="w-3.5 h-3.5 inline mr-1 text-navy-500" />
                        Pasajeros
                      </label>
                      <select
                        value={form.passengers}
                        onChange={e => setForm(f => ({ ...f, passengers: +e.target.value }))}
                        className="input-field"
                      >
                        {[1,2,3,4,5,6,7,8,9].map(n => (
                          <option key={n} value={n}>{n} {n === 1 ? 'pasajero' : 'pasajeros'}</option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="label">Clase</label>
                      <select
                        value={form.seat_class}
                        onChange={e => setForm(f => ({ ...f, seat_class: e.target.value }))}
                        className="input-field"
                      >
                        <option value="ECONOMY">Económica</option>
                        <option value="BUSINESS">Business</option>
                        <option value="FIRST">Primera</option>
                      </select>
                    </div>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full btn-primary flex items-center justify-center gap-2 py-4 text-base"
                >
                  {loading ? (
                    <span className="flex items-center gap-2">
                      <div className="w-5 h-5 border-2 border-navy-800/30 border-t-navy-800 rounded-full animate-spin" />
                      Buscando vuelos...
                    </span>
                  ) : (
                    <>
                      <Search className="w-5 h-5" />
                      Buscar vuelos
                    </>
                  )}
                </button>
              </form>
            </div>
          </div>
        </div>
      </section>

      {/* ─── BANNER DISPONIBILIDAD DEL SERVICIO ── */}
      {serviceStatus && serviceStatus.modo !== 'NORMAL' && (
        <div className={`px-4 py-3 text-sm font-medium flex items-center gap-3 ${
          serviceStatus.disponible
            ? 'bg-amber-50 border-b border-amber-200 text-amber-800'
            : 'bg-red-50 border-b border-red-200 text-red-800'
        }`}>
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span>{serviceStatus.mensaje_usuario}</span>
        </div>
      )}

      {/* ─── CARACTERÍSTICAS ──────────────────── */}
      <section className="py-16 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {FEATURES.map((feat) => (
              <div key={feat.title} className="text-center p-6">
                <div className="w-12 h-12 bg-navy-50 rounded-xl flex items-center justify-center
                               mx-auto mb-4">
                  <feat.icon className="w-6 h-6 text-navy-500" />
                </div>
                <h3 className="font-semibold text-navy-800 mb-2">{feat.title}</h3>
                <p className="text-gray-500 text-sm">{feat.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── CÓMO FUNCIONA ──────────────────── */}
      <section className="py-16 bg-gray-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="text-center mb-10">
            <h2 className="section-title mb-3">¿Cómo reservar?</h2>
            <p className="text-gray-500 max-w-xl mx-auto">
              Completa tu reserva en tres pasos simples
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-8 max-w-3xl mx-auto">
            {[
              { step: '1', title: 'Busca tu vuelo', desc: 'Ingresa origen, destino y fecha para ver los vuelos disponibles en tiempo real.' },
              { step: '2', title: 'Elige tu asiento', desc: 'Selecciona la clase y el asiento de tu preferencia en el plano del avión.' },
              { step: '3', title: 'Confirma y vuela', desc: 'Completa tus datos, paga y recibe tu boleto electrónico al instante.' },
            ].map(item => (
              <div key={item.step} className="text-center">
                <div className="w-12 h-12 bg-navy-500 text-white rounded-full flex items-center justify-center
                               mx-auto mb-4 font-bold text-lg">
                  {item.step}
                </div>
                <h3 className="font-semibold text-navy-800 mb-2">{item.title}</h3>
                <p className="text-gray-500 text-sm">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── BANNER SISTEMA DISTRIBUIDO ────────── */}
      <section className="py-12 bg-navy-800 text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="flex flex-col md:flex-row items-center justify-between gap-8">
            <div>
              <h2 className="font-display font-bold text-2xl md:text-3xl mb-2">
                Respaldado por tecnología distribuida
              </h2>
              <p className="text-gray-300 max-w-xl">
                Nuestro sistema opera con 3 nodos sincronizados usando relojes de Lamport
                y relojes vectoriales para garantizar consistencia en cada operación.
              </p>
            </div>
            <div className="flex items-center gap-6">
              <div className="text-center">
                <div className="text-3xl font-bold text-gold-400">3</div>
                <div className="text-xs text-gray-400">Nodos distribuidos</div>
              </div>
              <div className="w-px h-12 bg-navy-600" />
              <div className="text-center">
                <div className="text-3xl font-bold text-gold-400">2</div>
                <div className="text-xs text-gray-400">Bases PostgreSQL</div>
              </div>
              <div className="w-px h-12 bg-navy-600" />
              <div className="text-center">
                <div className="text-3xl font-bold text-gold-400">1</div>
                <div className="text-xs text-gray-400">Cola MongoDB</div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}
