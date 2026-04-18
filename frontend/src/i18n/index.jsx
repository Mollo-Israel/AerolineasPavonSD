/**
 * Sistema de internacionalización – Aerolíneas Pavón
 * Soporta: español (es) — principal | inglés (en) — secundario
 *
 * Uso:
 *   import { useI18n } from '../i18n'
 *   const { t, lang, setLang } = useI18n()
 *   t('nav.home')           // → "Inicio" (es) / "Home" (en)
 *   t('common.loading')     // → "Cargando..."
 */
import { createContext, useContext, useState, useCallback } from 'react'
import es from './es.json'
import en from './en.json'

const TRANSLATIONS = { es, en }
const DEFAULT_LANG = 'es'

const I18nContext = createContext(null)

export function I18nProvider({ children }) {
  const stored = (typeof localStorage !== 'undefined' && localStorage.getItem('lang')) || DEFAULT_LANG
  const [lang, setLangState] = useState(stored)

  const setLang = useCallback((newLang) => {
    if (TRANSLATIONS[newLang]) {
      setLangState(newLang)
      if (typeof localStorage !== 'undefined') {
        localStorage.setItem('lang', newLang)
      }
    }
  }, [])

  /**
   * Traduce una clave con separación por puntos.
   * @param {string} key - ej: 'nav.home', 'status.DELAYED'
   * @param {Object} [vars] - Sustituciones: { name: 'Juan' } → reemplaza {name}
   * @returns {string}
   */
  const t = useCallback((key, vars = {}) => {
    const dict = TRANSLATIONS[lang] || TRANSLATIONS[DEFAULT_LANG]
    const parts = key.split('.')
    let value = dict
    for (const part of parts) {
      value = value?.[part]
      if (value === undefined) break
    }

    // Fallback a español si no hay traducción
    if (value === undefined) {
      let fallback = TRANSLATIONS[DEFAULT_LANG]
      for (const part of parts) {
        fallback = fallback?.[part]
        if (fallback === undefined) break
      }
      value = fallback ?? key
    }

    if (typeof value !== 'string') return key

    // Sustituir variables {var}
    return Object.entries(vars).reduce(
      (acc, [k, v]) => acc.replace(new RegExp(`\\{${k}\\}`, 'g'), String(v)),
      value
    )
  }, [lang])

  return (
    <I18nContext.Provider value={{ t, lang, setLang, availableLangs: Object.keys(TRANSLATIONS) }}>
      {children}
    </I18nContext.Provider>
  )
}

export function useI18n() {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n debe usarse dentro de <I18nProvider>')
  return ctx
}

/** Hook de conveniencia: solo la función t */
export function useT() {
  return useI18n().t
}
