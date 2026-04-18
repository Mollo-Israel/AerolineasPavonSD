import { useState } from 'react'
import { Plane, Search, Download, AlertCircle, Clock, MapPin, User, CreditCard, Info } from 'lucide-react'
import { ticketsApi } from '../services/api'
import { formatDateTime, formatPrice, getSeatClassLabel, getTicketStatusLabel } from '../utils/formatters'
import toast from 'react-hot-toast'
import { Link } from 'react-router-dom'

export default function MyTicketPage() {
  const [ticketNum, setTicketNum] = useState('')
  const [ticket, setTicket] = useState(null)
  const [loading, setLoading] = useState(false)

  async function handleSearch(e) {
    e.preventDefault()
    if (!ticketNum.trim()) return
    setLoading(true)
    try {
      const data = await ticketsApi.get(ticketNum.trim().toUpperCase())
      setTicket(data)
    } catch (e) {
      toast.error('Boleto no encontrado')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 py-12">
      <div className="mb-8 text-center">
        <div className="w-16 h-16 bg-navy-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
          <Plane className="w-8 h-8 text-navy-600" />
        </div>
        <h1 className="section-title mb-2">Consultar mi boleto</h1>
        <p className="text-gray-500">Ingresa el número de tu boleto para ver todos los detalles</p>
      </div>

      <form onSubmit={handleSearch} className="card p-6 mb-6">
        <label className="label">Número de boleto</label>
        <div className="flex gap-3">
          <input
            type="text"
            placeholder="Ej: AP1234567890"
            value={ticketNum}
            onChange={e => setTicketNum(e.target.value.toUpperCase())}
            className="input-field flex-1 font-mono tracking-widest"
          />
          <button type="submit" disabled={loading} className="btn-secondary px-5">
            {loading ? (
              <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            ) : (
              <Search className="w-5 h-5" />
            )}
          </button>
        </div>
      </form>

      {ticket && (
        <div className="card overflow-hidden animate-slide-up">
          <div className="bg-hero-gradient p-5 text-white">
            <div className="flex justify-between items-start">
              <div>
                <p className="text-gray-400 text-xs mb-1">AEROLÍNEAS PAVÓN</p>
                <p className="font-mono font-bold text-gold-400 text-xl tracking-widest">
                  {ticket.numero_boleto}
                </p>
              </div>
              <span className={`badge ${ticket.estado === 'ACTIVE' ? 'badge-success' : 'badge-warning'}`}>
                {getTicketStatusLabel(ticket.estado)}
              </span>
            </div>
            <div className="flex items-center gap-4 mt-4">
              <div>
                <p className="text-3xl font-display font-black">{ticket.origen.iata}</p>
                <p className="text-gray-400 text-xs">{ticket.origen.ciudad}</p>
              </div>
              <div className="flex-1 flex items-center gap-2">
                <div className="flex-1 h-px bg-white/20" />
                <Plane className="w-4 h-4 text-gold-400 rotate-45" />
                <div className="flex-1 h-px bg-white/20" />
              </div>
              <div className="text-right">
                <p className="text-3xl font-display font-black">{ticket.destino.iata}</p>
                <p className="text-gray-400 text-xs">{ticket.destino.ciudad}</p>
              </div>
            </div>
          </div>

          <div className="p-5 space-y-5">
            {/* Ruta y vuelo */}
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 flex items-center gap-1">
                <MapPin className="w-3 h-3" /> Detalles del vuelo
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm">
                {[
                  ['Vuelo', ticket.vuelo.numero],
                  ['Aeronave', ticket.vuelo.aeronave || '—'],
                  ['Estado del vuelo', ticket.vuelo.estado || '—'],
                  ['Origen', `${ticket.origen.iata} – ${ticket.origen.ciudad}, ${ticket.origen.pais}`],
                  ['Destino', `${ticket.destino.iata} – ${ticket.destino.ciudad}, ${ticket.destino.pais}`],
                  ['Salida', formatDateTime(ticket.vuelo.salida)],
                  ['Llegada', formatDateTime(ticket.vuelo.llegada)],
                  ['Duración', ticket.vuelo.duracion_minutos ? `${Math.floor(ticket.vuelo.duracion_minutos / 60)}h ${ticket.vuelo.duracion_minutos % 60}m` : '—'],
                  ['Puerta', ticket.vuelo.puerta || '—'],
                ].map(([k, v]) => (
                  <div key={k}>
                    <p className="text-xs text-gray-400 uppercase tracking-wider">{k}</p>
                    <p className="font-semibold text-navy-700 mt-0.5 text-sm">{v}</p>
                  </div>
                ))}
              </div>
            </div>

            <hr className="border-gray-100" />

            {/* Pasajero y asiento */}
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 flex items-center gap-1">
                <User className="w-3 h-3" /> Pasajero y asiento
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm">
                {[
                  ['Nombre completo', ticket.pasajero.nombre_completo],
                  ['Documento', ticket.pasajero.documento],
                  ['Email', ticket.pasajero.email],
                  ['Teléfono', ticket.pasajero.telefono || '—'],
                  ['Asiento', ticket.asiento || 'Por asignar'],
                  ['Clase', getSeatClassLabel(ticket.clase)],
                ].map(([k, v]) => (
                  <div key={k}>
                    <p className="text-xs text-gray-400 uppercase tracking-wider">{k}</p>
                    <p className="font-semibold text-navy-700 mt-0.5 text-sm">{v}</p>
                  </div>
                ))}
              </div>
            </div>

            <hr className="border-gray-100" />

            {/* Pago y estado */}
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 flex items-center gap-1">
                <CreditCard className="w-3 h-3" /> Pago y estado
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm">
                {[
                  ['Precio pagado', formatPrice(ticket.precio_pagado)],
                  ['Estado boleto', getTicketStatusLabel(ticket.estado)],
                  ['Emitido', formatDateTime(ticket.emitido_en)],
                  ...(ticket.devolucion_solicitada ? [['Devolución solicitada', formatDateTime(ticket.devolucion_solicitada)]] : []),
                  ...(ticket.devolucion_completada ? [['Devolución completada', formatDateTime(ticket.devolucion_completada)]] : []),
                ].map(([k, v]) => (
                  <div key={k}>
                    <p className="text-xs text-gray-400 uppercase tracking-wider">{k}</p>
                    <p className="font-semibold text-navy-700 mt-0.5 text-sm">{v}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Info de consistencia (para defensa) */}
            {(ticket.lamport_timestamp || ticket.vector_clock) && (
              <div className="bg-blue-50 rounded-xl p-3 text-xs text-blue-700 border border-blue-100">
                <p className="font-semibold flex items-center gap-1 mb-1">
                  <Info className="w-3 h-3" /> Trazabilidad distribuida
                </p>
                {ticket.lamport_timestamp && (
                  <p>Reloj Lamport: <span className="font-mono">{ticket.lamport_timestamp}</span></p>
                )}
                {ticket.vector_clock && (
                  <p>Reloj vectorial: <span className="font-mono">{JSON.stringify(ticket.vector_clock)}</span></p>
                )}
              </div>
            )}

            <div className="flex gap-3">
              <a
                href={ticketsApi.downloadPdf(ticket.numero_boleto)}
                download
                target="_blank"
                rel="noreferrer"
                className="btn-primary flex items-center gap-2 flex-1 justify-center"
                onClick={() => toast.success('Descargando boleto...')}
              >
                <Download className="w-4 h-4" />
                Descargar PDF
              </a>
              {ticket.estado === 'ACTIVE' && (
                <Link to="/cancelar" className="btn-outline flex items-center gap-2 flex-1 justify-center text-sm">
                  <AlertCircle className="w-4 h-4" />
                  Solicitar devolución
                </Link>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
