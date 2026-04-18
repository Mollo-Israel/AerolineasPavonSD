import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { CheckCircle, Download, Plane, User, Calendar, AlertCircle, ExternalLink } from 'lucide-react'
import { ticketsApi } from '../services/api'
import { formatDateTime, formatDuration, formatPrice, getSeatClassLabel, getTicketStatusLabel } from '../utils/formatters'
import toast from 'react-hot-toast'

export default function ConfirmationPage() {
  const { ticketNumber } = useParams()
  const [ticket, setTicket] = useState(null)
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState(false)

  useEffect(() => {
    loadTicket()
  }, [ticketNumber])

  async function loadTicket() {
    try {
      const data = await ticketsApi.get(ticketNumber)
      setTicket(data)
    } catch (e) {
      toast.error('No se pudo cargar el boleto')
    } finally {
      setLoading(false)
    }
  }

  function handleDownloadPdf() {
    setDownloading(true)
    const url = ticketsApi.downloadPdf(ticketNumber)
    const a = document.createElement('a')
    a.href = url
    a.download = `boleto_${ticketNumber}.pdf`
    a.target = '_blank'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    setTimeout(() => setDownloading(false), 2000)
    toast.success('Descargando tu boleto...')
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="w-10 h-10 border-4 border-navy-100 border-t-navy-500 rounded-full animate-spin" />
      </div>
    )
  }

  if (!ticket) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-4">
        <AlertCircle className="w-12 h-12 text-red-400" />
        <p className="text-gray-600">Boleto no encontrado</p>
        <Link to="/" className="btn-secondary">Ir al inicio</Link>
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12">
      {/* Header de éxito */}
      <div className="text-center mb-8 animate-slide-up">
        <div className="w-20 h-20 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-4">
          <CheckCircle className="w-10 h-10 text-green-500" />
        </div>
        <h1 className="font-display font-bold text-3xl text-navy-800 mb-2">
          ¡Compra confirmada!
        </h1>
        <p className="text-gray-500">
          Tu boleto ha sido emitido exitosamente. Recuerda llevar este documento al aeropuerto.
        </p>
      </div>

      {/* Tarjeta del boleto */}
      <div className="card overflow-hidden shadow-xl mb-6 animate-slide-up">
        {/* Header del boleto */}
        <div className="bg-hero-gradient p-6 text-white">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-gold-400 rounded-lg flex items-center justify-center">
                <Plane className="w-4 h-4 text-navy-800" />
              </div>
              <span className="font-display font-bold">Aerolíneas Pavón</span>
            </div>
            <div className="text-right">
              <p className="text-gray-400 text-xs">Boleto Electrónico</p>
              <p className="font-mono font-bold text-gold-400 text-lg tracking-widest">
                {ticket.numero_boleto}
              </p>
            </div>
          </div>

          {/* Ruta */}
          <div className="flex items-center gap-4">
            <div>
              <p className="text-5xl font-display font-black">{ticket.origen.iata}</p>
              <p className="text-gray-300 text-sm">{ticket.origen.ciudad}</p>
              <p className="text-gray-400 text-xs">{ticket.origen.aeropuerto}</p>
            </div>
            <div className="flex-1 flex flex-col items-center gap-1">
              <p className="text-gray-400 text-xs">{formatDuration(
                ticket.vuelo.duracion_minutos
              )}</p>
              <div className="flex items-center gap-2 w-full">
                <div className="flex-1 h-px bg-white/20" />
                <Plane className="w-5 h-5 text-gold-400 rotate-45" />
                <div className="flex-1 h-px bg-white/20" />
              </div>
              <p className="text-xs text-green-400">Vuelo directo</p>
            </div>
            <div className="text-right">
              <p className="text-5xl font-display font-black">{ticket.destino.iata}</p>
              <p className="text-gray-300 text-sm">{ticket.destino.ciudad}</p>
              <p className="text-gray-400 text-xs">{ticket.destino.aeropuerto}</p>
            </div>
          </div>
        </div>

        {/* Detalles */}
        <div className="p-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
            {[
              { label: 'Vuelo', value: ticket.vuelo.numero },
              { label: 'Fecha salida', value: formatDateTime(ticket.vuelo.salida) },
              { label: 'Fecha llegada', value: formatDateTime(ticket.vuelo.llegada) },
              { label: 'Puerta', value: ticket.vuelo.puerta || 'Por confirmar' },
            ].map(item => (
              <div key={item.label}>
                <p className="text-xs text-gray-400 uppercase tracking-wider">{item.label}</p>
                <p className="font-semibold text-navy-700 mt-0.5">{item.value}</p>
              </div>
            ))}
          </div>

          <div className="border-t border-dashed border-gray-200 my-4" />

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
            {[
              { label: 'Pasajero', value: ticket.pasajero.nombre_completo },
              { label: 'Documento', value: ticket.pasajero.documento },
              { label: 'Asiento', value: ticket.asiento || 'Por asignar', highlight: true },
              { label: 'Clase', value: getSeatClassLabel(ticket.clase) },
            ].map(item => (
              <div key={item.label}>
                <p className="text-xs text-gray-400 uppercase tracking-wider">{item.label}</p>
                <p className={`font-semibold mt-0.5 ${item.highlight ? 'text-2xl text-gold-600' : 'text-navy-700'}`}>
                  {item.value}
                </p>
              </div>
            ))}
          </div>

          <div className="border-t border-gray-100 pt-4 flex items-center justify-between">
            <div>
              <p className="text-xs text-gray-400">Total pagado</p>
              <p className="text-3xl font-display font-bold text-navy-700">
                {formatPrice(ticket.precio_pagado)}
              </p>
            </div>
            <div className="text-right">
              <p className="text-xs text-gray-400">Estado del boleto</p>
              <span className="badge badge-success text-sm mt-1">
                ✓ {getTicketStatusLabel(ticket.estado)}
              </span>
            </div>
          </div>
        </div>

        {/* Footer con metadatos distribuidos */}
        <div className="bg-gray-50 border-t border-gray-100 px-6 py-3">
          <div className="flex flex-wrap gap-4 text-xs text-gray-400 font-mono">
            <span>Emitido: {formatDateTime(ticket.emitido_en)}</span>
            <span>Lamport: {ticket.lamport_timestamp}</span>
            <span>Nodo: 1 (Principal)</span>
          </div>
        </div>
      </div>

      {/* Acciones */}
      <div className="flex flex-col sm:flex-row gap-3 mb-8">
        <button
          onClick={handleDownloadPdf}
          disabled={downloading}
          className="btn-primary flex items-center justify-center gap-2 flex-1 py-4"
        >
          <Download className="w-5 h-5" />
          {downloading ? 'Generando PDF...' : 'Descargar boleto PDF'}
        </button>
        <Link to="/mi-boleto" className="btn-outline flex items-center justify-center gap-2 flex-1 py-4">
          <ExternalLink className="w-5 h-5" />
          Ver mis boletos
        </Link>
      </div>

      {/* Instrucciones */}
      <div className="card p-5">
        <h3 className="font-semibold text-navy-800 mb-3">Información importante</h3>
        <ul className="space-y-2 text-sm text-gray-600">
          <li className="flex items-start gap-2">
            <span className="text-gold-500 mt-0.5">•</span>
            Preséntese en el aeropuerto con al menos <strong>2 horas de anticipación</strong> para vuelos nacionales y <strong>3 horas</strong> para internacionales.
          </li>
          <li className="flex items-start gap-2">
            <span className="text-gold-500 mt-0.5">•</span>
            Lleve su documento de identidad original que coincida con los datos del boleto.
          </li>
          <li className="flex items-start gap-2">
            <span className="text-gold-500 mt-0.5">•</span>
            Para cancelaciones y devoluciones, use la sección <strong>"Cancelar / Devolver"</strong> con su número de boleto.
          </li>
          <li className="flex items-start gap-2">
            <span className="text-gold-500 mt-0.5">•</span>
            Equipaje de mano: hasta 10 kg. Equipaje facturado según tu tarifa.
          </li>
        </ul>
      </div>
    </div>
  )
}
