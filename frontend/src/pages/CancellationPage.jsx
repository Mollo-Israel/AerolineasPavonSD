import { useState } from 'react'
import { AlertTriangle, Search, ArrowLeft, Clock, CheckCircle } from 'lucide-react'
import { ticketsApi } from '../services/api'
import { formatDateTime, formatPrice, getSeatClassLabel } from '../utils/formatters'
import toast from 'react-hot-toast'
import { Link } from 'react-router-dom'

export default function CancellationPage() {
  const [ticketNum, setTicketNum] = useState('')
  const [ticket, setTicket] = useState(null)
  const [loading, setLoading] = useState(false)
  const [refundResult, setRefundResult] = useState(null)
  const [reason, setReason] = useState('')
  const [refundStatus, setRefundStatus] = useState(null)

  async function handleLookup(e) {
    e.preventDefault()
    if (!ticketNum.trim()) return
    setLoading(true)
    setTicket(null)
    setRefundResult(null)
    try {
      const data = await ticketsApi.get(ticketNum.trim().toUpperCase())
      setTicket(data)
    } catch (e) {
      toast.error(e.message || 'Boleto no encontrado')
    } finally {
      setLoading(false)
    }
  }

  async function handleRequestRefund() {
    if (!reason.trim()) { toast.error('Indica el motivo de la devolución'); return }
    setLoading(true)
    try {
      const result = await ticketsApi.requestRefund({ ticket_number: ticket.numero_boleto, reason })
      setRefundResult(result)
      toast.success('Solicitud de devolución registrada')
    } catch (e) {
      toast.error(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function checkRefundStatus() {
    setLoading(true)
    try {
      const status = await ticketsApi.getRefundStatus(ticket.numero_boleto)
      setRefundStatus(status)
    } catch (e) {
      toast.error('Error verificando estado')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 py-12">
      <Link to="/" className="flex items-center gap-2 text-sm text-gray-500 hover:text-navy-600 mb-8">
        <ArrowLeft className="w-4 h-4" />
        Volver al inicio
      </Link>

      <div className="mb-8">
        <h1 className="section-title mb-2">Cancelación y devoluciones</h1>
        <p className="text-gray-500">
          Ingresa el número de tu boleto para ver opciones de devolución.
          Las devoluciones se procesan en aproximadamente 15 minutos.
        </p>
      </div>

      {/* Búsqueda */}
      <form onSubmit={handleLookup} className="card p-6 mb-6">
        <label className="label">Número de boleto</label>
        <div className="flex gap-3">
          <input
            type="text"
            placeholder="Ej: AP1234567890"
            value={ticketNum}
            onChange={e => setTicketNum(e.target.value.toUpperCase())}
            className="input-field flex-1 font-mono"
            maxLength={12}
          />
          <button type="submit" disabled={loading} className="btn-secondary px-5">
            <Search className="w-5 h-5" />
          </button>
        </div>
      </form>

      {/* Resultado */}
      {ticket && !refundResult && (
        <div className="card p-6 animate-slide-up">
          <h2 className="font-semibold text-navy-800 mb-4">Información del boleto</h2>

          <div className="bg-gray-50 rounded-xl p-4 mb-4">
            <div className="grid grid-cols-2 gap-3 text-sm">
              {[
                ['Número', ticket.numero_boleto],
                ['Estado', ticket.estado],
                ['Pasajero', ticket.pasajero.nombre_completo],
                ['Vuelo', ticket.vuelo.numero],
                ['Ruta', `${ticket.origen.iata} → ${ticket.destino.iata}`],
                ['Salida', formatDateTime(ticket.vuelo.salida)],
                ['Clase', getSeatClassLabel(ticket.clase)],
                ['Asiento', ticket.asiento || 'N/A'],
              ].map(([k, v]) => (
                <div key={k}>
                  <span className="text-gray-400 text-xs uppercase tracking-wider">{k}</span>
                  <p className="font-medium text-navy-700">{v}</p>
                </div>
              ))}
            </div>
          </div>

          {ticket.estado !== 'ACTIVE' ? (
            <div className="flex items-center gap-3 p-4 bg-yellow-50 border border-yellow-200 rounded-xl text-sm">
              <AlertTriangle className="w-5 h-5 text-yellow-600 shrink-0" />
              <span className="text-yellow-800">
                Este boleto está en estado <strong>{ticket.estado}</strong> y no se puede solicitar devolución.
              </span>
            </div>
          ) : (
            <>
              <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 mb-4">
                <div className="flex items-start gap-3">
                  <Clock className="w-5 h-5 text-amber-600 mt-0.5 shrink-0" />
                  <div className="text-sm">
                    <p className="font-medium text-amber-800 mb-1">Política de devoluciones</p>
                    <p className="text-amber-700">
                      Tu devolución de <strong>{formatPrice(ticket.precio_pagado)}</strong> será procesada
                      en aproximadamente <strong>15 minutos</strong> después de confirmada la solicitud.
                      Esto es parte de la política de consistencia eventual del sistema distribuido.
                    </p>
                  </div>
                </div>
              </div>

              <div className="mb-4">
                <label className="label">Motivo de la devolución *</label>
                <textarea
                  value={reason}
                  onChange={e => setReason(e.target.value)}
                  placeholder="Ej: Cambio de planes, emergencia familiar, etc."
                  className="input-field min-h-[80px] resize-none"
                />
              </div>

              <button
                onClick={handleRequestRefund}
                disabled={loading || !reason.trim()}
                className="btn-danger w-full flex items-center justify-center gap-2"
              >
                {loading ? (
                  <><div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" /> Procesando...</>
                ) : (
                  <><AlertTriangle className="w-4 h-4" /> Solicitar devolución</>
                )}
              </button>
            </>
          )}
        </div>
      )}

      {/* Resultado de la solicitud */}
      {refundResult && (
        <div className="card p-6 animate-slide-up">
          <div className="flex items-center gap-3 mb-5">
            <div className="w-10 h-10 bg-green-100 rounded-xl flex items-center justify-center">
              <CheckCircle className="w-5 h-5 text-green-600" />
            </div>
            <div>
              <h2 className="font-semibold text-navy-800">Solicitud registrada</h2>
              <p className="text-sm text-gray-500">Tu solicitud de devolución fue recibida</p>
            </div>
          </div>

          <div className="space-y-3 text-sm mb-5">
            {[
              ['Boleto', refundResult.numero_boleto],
              ['Monto a devolver', formatPrice(refundResult.monto_a_devolver)],
              ['Procesamiento estimado', new Date(refundResult.procesamiento_estimado).toLocaleString('es-VE')],
              ['Retardo (consistencia eventual)', refundResult.retardo_consistencia_eventual],
            ].map(([k, v]) => (
              <div key={k} className="flex justify-between">
                <span className="text-gray-500">{k}</span>
                <span className="font-medium text-navy-700">{v}</span>
              </div>
            ))}
          </div>

          <div className="bg-navy-50 rounded-xl p-3 text-sm text-navy-600 mb-4">
            <p className="font-medium mb-1">Sobre la consistencia eventual</p>
            <p className="text-xs text-navy-500">{refundResult.nota}</p>
          </div>

          <button
            onClick={checkRefundStatus}
            disabled={loading}
            className="btn-outline w-full"
          >
            Verificar estado de devolución
          </button>

          {refundStatus && (
            <div className="mt-4 p-4 bg-gray-50 rounded-xl text-sm space-y-2">
              <p className="font-medium text-navy-700">Estado de la devolución:</p>
              {[
                ['Estado', refundStatus.estado_devolucion],
                ['Estado del boleto', refundStatus.estado_boleto],
                ['Segundos restantes', refundStatus.segundos_restantes ? `${refundStatus.segundos_restantes}s` : 'Completada'],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between">
                  <span className="text-gray-500">{k}</span>
                  <span className="font-medium">{v}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
