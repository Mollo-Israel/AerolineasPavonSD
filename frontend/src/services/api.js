/**
 * Capa de servicios API – Aerolíneas Pavón
 * Centraliza todas las llamadas al backend FastAPI.
 */
import axios from 'axios'

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

// Interceptor: manejo global de errores
api.interceptors.response.use(
  (res) => res,
  (err) => {
    const msg = err.response?.data?.detail || err.message || 'Error de conexión'
    return Promise.reject(new Error(msg))
  }
)

// ─── AEROPUERTOS ─────────────────────────────────
export const airportsApi = {
  search: (q) => api.get(`/api/airports/?search=${encodeURIComponent(q)}`).then(r => r.data.aeropuertos),
  list: () => api.get('/api/airports/').then(r => r.data.aeropuertos),
}

// ─── VUELOS ──────────────────────────────────────
export const flightsApi = {
  search: (params) => api.get('/api/flights/search', { params }).then(r => r.data),
  routes: (params) => api.get('/api/flights/routes', { params }).then(r => r.data),
  matrixRoutes: (params) =>
    api.get('/api/flights/routes', { params: { ...params, graph_source: 'matrix' } }).then(r => r.data),
  tsp: (params) => api.get('/api/flights/tsp', { params }).then(r => r.data),
  matrixTsp: (params) =>
    api.get('/api/flights/tsp', { params: { ...params, graph_source: 'matrix' } }).then(r => r.data),
  getById: (id) => api.get(`/api/flights/${id}`).then(r => r.data),
  getSeats: (id, clase) => api.get(`/api/flights/${id}/seats`, { params: { seat_class: clase } }).then(r => r.data),
  updateStatus: (id, status) => api.put(`/api/flights/${id}/status`, null, { params: { status } }).then(r => r.data),
}

// ─── RESERVAS ────────────────────────────────────
export const bookingsApi = {
  create: (data) => api.post('/api/bookings/', data).then(r => r.data),
  get: (code) => api.get(`/api/bookings/${code}`).then(r => r.data),
  confirm: (booking_code) => api.post('/api/bookings/confirm', { booking_code }).then(r => r.data),
  cancel: (code) => api.delete(`/api/bookings/${code}`).then(r => r.data),
}

// ─── BOLETOS ─────────────────────────────────────
export const ticketsApi = {
  get: (num) => api.get(`/api/tickets/${num}`).then(r => r.data),
  downloadPdf: (num) => `${BASE_URL}/api/tickets/${num}/pdf`,
  requestRefund: (data) => api.post('/api/tickets/refund', data).then(r => r.data),
  getRefundStatus: (num) => api.get(`/api/tickets/refund/${num}/status`).then(r => r.data),
  getWalletPass: (num) => api.get(`/api/tickets/${num}/wallet`).then(r => r.data),
}

// ─── ADMINISTRACIÓN ──────────────────────────────
export const adminApi = {
  globalDashboard: () => api.get('/api/admin/dashboard/global').then(r => r.data),
  flightDashboard: (id) => api.get(`/api/admin/dashboard/flight/${id}`).then(r => r.data),
  listFlights: (params) => api.get('/api/admin/flights/list', { params }).then(r => r.data),
  getSyncEvents: (limit) => api.get('/api/admin/sync/events', { params: { limit } }).then(r => r.data),
  datasetMetrics: () => api.get('/api/admin/dataset/metrics').then(r => r.data),
}

// ─── SINCRONIZACIÓN ──────────────────────────────
export const syncApi = {
  getState: () => api.get('/api/sync/state').then(r => r.data),
  triggerSync: () => api.post('/api/sync/trigger').then(r => r.data),
  simulateConflict: () => api.post('/api/sync/simulate-conflict').then(r => r.data),
  simulateNodeFailure: () => api.post('/api/sync/simulate-node-failure').then(r => r.data),
  serviceCheck: (origin = 'CCS', destination = 'BOG') =>
    api.get('/api/sync/service-check', { params: { origin, destination } }).then(r => r.data),
  nodeRouting: () => api.get('/api/sync/node-routing').then(r => r.data),
}

// ─── CARGA CSV ───────────────────────────────────
export const loaderApi = {
  uploadCsv: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/api/loader/upload-csv', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
    }).then(r => r.data)
  },
  getTemplate: () => api.get('/api/loader/template').then(r => r.data),
}

// ─── SALUD ───────────────────────────────────────
export const healthApi = {
  check: () => api.get('/api/health').then(r => r.data),
}
