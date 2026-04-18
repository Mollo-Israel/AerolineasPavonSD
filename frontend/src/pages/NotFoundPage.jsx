import { Link } from 'react-router-dom'
import { Plane, Home } from 'lucide-react'

export default function NotFoundPage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] px-4 text-center">
      <div className="w-20 h-20 bg-navy-100 rounded-full flex items-center justify-center mx-auto mb-6">
        <Plane className="w-10 h-10 text-navy-400 rotate-45" />
      </div>
      <h1 className="font-display font-bold text-6xl text-navy-200 mb-4">404</h1>
      <h2 className="text-2xl font-semibold text-navy-700 mb-2">Página no encontrada</h2>
      <p className="text-gray-500 mb-8">La página que buscas no existe o fue movida.</p>
      <Link to="/" className="btn-primary flex items-center gap-2">
        <Home className="w-4 h-4" />
        Volver al inicio
      </Link>
    </div>
  )
}
