import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { consumeLaunchParams } from './lib/session'

// Resolve Instagram links before React reads the route or the cached vault.
consumeLaunchParams()
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
