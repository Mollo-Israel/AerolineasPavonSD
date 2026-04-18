import { Routes, Route } from 'react-router-dom'
import Navbar from './components/layout/Navbar'
import Footer from './components/layout/Footer'
import HomePage from './pages/HomePage'
import SearchResultsPage from './pages/SearchResultsPage'
import BookingPage from './pages/BookingPage'
import ConfirmationPage from './pages/ConfirmationPage'
import CancellationPage from './pages/CancellationPage'
import MyTicketPage from './pages/MyTicketPage'
import AdminDashboard from './pages/AdminDashboard'
import FlightDashboard from './pages/FlightDashboard'
import SyncMonitorPage from './pages/SyncMonitorPage'
import NotFoundPage from './pages/NotFoundPage'
import MatrixRoutePreviewPage from './pages/MatrixRoutePreviewPage'

export default function App() {
  return (
    <div className="min-h-screen flex flex-col bg-gray-50">
      <Navbar />
      <main className="flex-1">
        <Routes>
          {/* Rutas públicas */}
          <Route path="/" element={<HomePage />} />
          <Route path="/vuelos" element={<SearchResultsPage />} />
          <Route path="/reservar/:flightId" element={<BookingPage />} />
          <Route path="/confirmacion/:ticketNumber" element={<ConfirmationPage />} />
          <Route path="/cancelar" element={<CancellationPage />} />
          <Route path="/mi-boleto" element={<MyTicketPage />} />

          {/* Rutas administrativas */}
          <Route path="/admin" element={<AdminDashboard />} />
          <Route path="/admin/vuelo/:flightId" element={<FlightDashboard />} />
          <Route path="/admin/sincronizacion" element={<SyncMonitorPage />} />

          <Route path="/ruta-preview" element={<MatrixRoutePreviewPage />} />

          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
      <Footer />
    </div>
  )
}
