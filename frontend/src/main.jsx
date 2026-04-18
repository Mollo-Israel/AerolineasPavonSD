import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import { I18nProvider } from './i18n/index.jsx'
import App from './App.jsx'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <I18nProvider>
      <App />
      <Toaster
        position="top-right"
        toastOptions={{
          duration: 4000,
          style: {
            background: '#1E3A5F',
            color: '#fff',
            borderRadius: '12px',
            border: '1px solid #C9A84C',
          },
          success: {
            iconTheme: { primary: '#C9A84C', secondary: '#fff' },
          },
          error: {
            style: { background: '#7f1d1d', border: '1px solid #ef4444' },
          },
        }}
      />
      </I18nProvider>
    </BrowserRouter>
  </React.StrictMode>
)
