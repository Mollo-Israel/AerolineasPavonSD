import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Plane, Menu, X, LayoutDashboard, RefreshCw, Globe } from 'lucide-react'
import clsx from 'clsx'
import { useI18n } from '../../i18n/index.jsx'

const navLinks = [
  { to: '/', label: 'Inicio' },
  { to: '/mi-boleto', label: 'Mi Boleto' },
  { to: '/cancelar', label: 'Cancelar / Devolver' },
]

const adminLinks = [
  { to: '/admin', label: 'Dashboard Global', icon: LayoutDashboard },
  { to: '/admin/sincronizacion', label: 'Sincronización', icon: RefreshCw },
]

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [adminOpen, setAdminOpen] = useState(false)
  const location = useLocation()
  const { t, lang, setLang } = useI18n()

  const isActive = (path) => location.pathname === path

  return (
    <header className="bg-navy-800 text-white shadow-lg sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-2 group">
            <div className="w-9 h-9 bg-gold-400 rounded-lg flex items-center justify-center
                            group-hover:bg-gold-300 transition-colors">
              <Plane className="w-5 h-5 text-navy-800" />
            </div>
            <div className="hidden sm:block">
              <span className="font-display font-bold text-lg text-white leading-none block">
                Aerolíneas Pavón
              </span>
              <span className="text-gold-400 text-xs font-medium leading-none">
                Vuela con nosotros
              </span>
            </div>
          </Link>

          {/* Nav desktop */}
          <nav className="hidden md:flex items-center gap-1">
            {navLinks.map(link => (
              <Link
                key={link.to}
                to={link.to}
                className={clsx(
                  'px-4 py-2 rounded-lg text-sm font-medium transition-colors',
                  isActive(link.to)
                    ? 'bg-navy-600 text-white'
                    : 'text-gray-300 hover:text-white hover:bg-navy-700'
                )}
              >
                {link.label}
              </Link>
            ))}

            {/* Admin dropdown */}
            <div className="relative ml-2">
              <button
                onClick={() => setAdminOpen(!adminOpen)}
                className="flex items-center gap-1 px-4 py-2 rounded-lg text-sm font-medium
                           text-gray-300 hover:text-white hover:bg-navy-700 transition-colors"
              >
                <LayoutDashboard className="w-4 h-4" />
                Admin
              </button>
              {adminOpen && (
                <div className="absolute right-0 top-full mt-1 w-56 bg-white rounded-xl
                               shadow-xl border border-gray-100 py-1 z-50 animate-fade-in">
                  {adminLinks.map(link => (
                    <Link
                      key={link.to}
                      to={link.to}
                      onClick={() => setAdminOpen(false)}
                      className="flex items-center gap-2 px-4 py-2 text-sm text-gray-700
                                 hover:bg-gray-50 transition-colors"
                    >
                      <link.icon className="w-4 h-4 text-navy-500" />
                      {link.label}
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </nav>

          {/* Selector de idioma */}
          <button
            onClick={() => setLang(lang === 'es' ? 'en' : 'es')}
            className="hidden md:flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium
                       text-gray-300 hover:text-white hover:bg-navy-700 transition-colors"
            title={lang === 'es' ? 'Switch to English' : 'Cambiar a Español'}
          >
            <Globe className="w-3.5 h-3.5" />
            {lang === 'es' ? 'EN' : 'ES'}
          </button>

          {/* Botón reservar (desktop) */}
          <Link
            to="/"
            className="hidden md:flex btn-primary py-2 px-5 text-sm items-center gap-2"
          >
            <Plane className="w-4 h-4" />
            {t('nav.bookFlight')}
          </Link>

          {/* Botón mobile */}
          <button
            className="md:hidden p-2 rounded-lg text-gray-300 hover:text-white"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>

        {/* Mobile menu */}
        {menuOpen && (
          <div className="md:hidden pb-4 border-t border-navy-700 mt-2 pt-2 animate-fade-in">
            {navLinks.map(link => (
              <Link
                key={link.to}
                to={link.to}
                onClick={() => setMenuOpen(false)}
                className="block px-4 py-2 text-gray-300 hover:text-white hover:bg-navy-700 rounded-lg"
              >
                {link.label}
              </Link>
            ))}
            <div className="border-t border-navy-700 my-2 pt-2">
              <p className="px-4 text-xs text-gray-500 uppercase tracking-wider mb-1">Admin</p>
              {adminLinks.map(link => (
                <Link
                  key={link.to}
                  to={link.to}
                  onClick={() => setMenuOpen(false)}
                  className="flex items-center gap-2 px-4 py-2 text-gray-300
                             hover:text-white hover:bg-navy-700 rounded-lg"
                >
                  <link.icon className="w-4 h-4" />
                  {link.label}
                </Link>
              ))}
            </div>
          </div>
        )}
      </div>
    </header>
  )
}
