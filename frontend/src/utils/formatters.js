/**
 * Utilidades de formato para la interfaz de usuario.
 */
import { format, parseISO, differenceInMinutes } from 'date-fns'
import { es } from 'date-fns/locale'

/**
 * Formatea una fecha ISO a texto legible en español.
 * @param {string} isoString
 * @param {string} fmt - Formato de fecha
 */
export function formatDate(isoString, fmt = "dd MMM yyyy") {
  if (!isoString) return '-'
  try {
    return format(parseISO(isoString), fmt, { locale: es })
  } catch {
    return isoString
  }
}

/**
 * Formatea fecha y hora juntos.
 */
export function formatDateTime(isoString) {
  return formatDate(isoString, "dd MMM yyyy HH:mm")
}

/**
 * Formatea solo la hora.
 */
export function formatTime(isoString) {
  return formatDate(isoString, "HH:mm")
}

/**
 * Convierte minutos a formato "Xh Ym".
 */
export function formatDuration(minutes) {
  if (!minutes) return '-'
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (h === 0) return `${m}m`
  if (m === 0) return `${h}h`
  return `${h}h ${m}m`
}

/**
 * Formatea precio en USD.
 */
export function formatPrice(amount) {
  if (amount == null) return '-'
  return new Intl.NumberFormat('es-VE', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
  }).format(amount)
}

/**
 * Retorna la etiqueta en español para un estado de vuelo.
 */
export function getFlightStatusLabel(status) {
  const labels = {
    SCHEDULED: 'Programado',
    BOARDING: 'Abordando',
    DEPARTED: 'Despegó',
    IN_FLIGHT: 'En vuelo',
    LANDED: 'Aterrizó',
    ARRIVED: 'Llegó',
    DELAYED: 'Retrasado',
    CANCELLED: 'Cancelado',
  }
  return labels[status] || status
}

/**
 * Retorna el color Tailwind para el badge de estado del vuelo.
 */
export function getFlightStatusColor(status) {
  const colors = {
    SCHEDULED: 'badge-info',
    BOARDING: 'badge-gold',
    DEPARTED: 'badge-navy',
    IN_FLIGHT: 'badge-navy',
    LANDED: 'badge-success',
    ARRIVED: 'badge-success',
    DELAYED: 'badge-warning',
    CANCELLED: 'badge-danger',
  }
  return colors[status] || 'badge-info'
}

/**
 * Retorna la etiqueta en español para la clase de asiento.
 */
export function getSeatClassLabel(cls) {
  return { ECONOMY: 'Económica', BUSINESS: 'Business', FIRST: 'Primera Clase' }[cls] || cls
}

/**
 * Retorna el estado de un boleto en español.
 */
export function getTicketStatusLabel(status) {
  const labels = {
    ACTIVE: 'Activo',
    USED: 'Utilizado',
    REFUND_REQUESTED: 'Devolución solicitada',
    REFUNDED: 'Devuelto',
    CANCELLED: 'Cancelado',
  }
  return labels[status] || status
}

/**
 * Trunca un UUID para mostrar.
 */
export function shortId(id) {
  if (!id) return '-'
  return id.substring(0, 8) + '...'
}

/**
 * Genera iniciales de un nombre completo.
 */
export function getInitials(name) {
  if (!name) return '?'
  return name.split(' ').map(n => n[0]).slice(0, 2).join('').toUpperCase()
}
