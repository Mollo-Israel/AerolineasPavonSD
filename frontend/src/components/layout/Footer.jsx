import { Link } from 'react-router-dom'
import { Plane, Mail, Phone, MapPin } from 'lucide-react'

export default function Footer() {
  return (
    <footer className="bg-navy-800 text-gray-400 mt-auto">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          {/* Brand */}
          <div className="col-span-1 md:col-span-2">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 bg-gold-400 rounded-lg flex items-center justify-center">
                <Plane className="w-4 h-4 text-navy-800" />
              </div>
              <span className="font-display font-bold text-white text-lg">Aerolíneas Pavón</span>
            </div>
            <p className="text-sm leading-relaxed mb-4">
              Sistema de reservas aéreas con tecnología distribuida de última generación.
              Conectando destinos con seguridad, eficiencia y elegancia.
            </p>
            <div className="space-y-1 text-sm">
              <div className="flex items-center gap-2">
                <Mail className="w-4 h-4 text-gold-400" />
                <span>servicios@aerolineaspabon.com</span>
              </div>
              <div className="flex items-center gap-2">
                <Phone className="w-4 h-4 text-gold-400" />
                <span>+58 800-PAVON (72866)</span>
              </div>
              <div className="flex items-center gap-2">
                <MapPin className="w-4 h-4 text-gold-400" />
                <span>Caracas, Venezuela</span>
              </div>
            </div>
          </div>

          {/* Servicios */}
          <div>
            <h3 className="text-white font-semibold mb-4">Servicios</h3>
            <ul className="space-y-2 text-sm">
              <li><Link to="/" className="hover:text-white transition-colors">Buscar vuelos</Link></li>
              <li><Link to="/mi-boleto" className="hover:text-white transition-colors">Consultar boleto</Link></li>
              <li><Link to="/cancelar" className="hover:text-white transition-colors">Cancelación y devoluciones</Link></li>
            </ul>
          </div>

          {/* Sistema */}
          <div>
            <h3 className="text-white font-semibold mb-4">Sistema</h3>
            <ul className="space-y-2 text-sm">
              <li><Link to="/admin" className="hover:text-white transition-colors">Dashboard Global</Link></li>
              <li><Link to="/admin/sincronizacion" className="hover:text-white transition-colors">Monitor de Sincronización</Link></li>
            </ul>
            <div className="mt-4 p-3 bg-navy-700 rounded-lg">
              <p className="text-xs text-gold-400 font-medium mb-1">Infraestructura distribuida</p>
              <div className="flex items-center gap-2 text-xs">
                <span className="w-2 h-2 rounded-full bg-green-400"></span>
                <span>Nodo 1 – PostgreSQL</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span className="w-2 h-2 rounded-full bg-green-400"></span>
                <span>Nodo 2 – PostgreSQL</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span className="w-2 h-2 rounded-full bg-green-400"></span>
                <span>Nodo 3 – MongoDB</span>
              </div>
            </div>
          </div>
        </div>

        <div className="border-t border-navy-700 mt-8 pt-6 flex flex-col sm:flex-row
                        justify-between items-center gap-4 text-xs text-gray-500">
          <p>© 2024 Aerolíneas Pavón S.A. Todos los derechos reservados.</p>
          <p>
            Práctica 3 – Sistemas Distribuidos |
            <span className="text-gold-500 ml-1">Sincronización de Procesos Distribuidos</span>
          </p>
        </div>
      </div>
    </footer>
  )
}
