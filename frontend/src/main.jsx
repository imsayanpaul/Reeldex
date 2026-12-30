import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { consumeLaunchParams, getToken, storage } from './lib/session'

// Resolve Instagram links before React reads the route or the cached vault.
consumeLaunchParams()
if (window.location.search === '?online=1') window.history.replaceState(null, '', '/' + window.location.hash)
storage.remove('reeldex_reel_details')
window.addEventListener('storage', event => {
  if (!event.key || event.key === 'reelmind_token') {
    for (const key of ['reeldex_chat', 'reeldex_chat_id', 'reeldex_chat_scope']) sessionStorage.removeItem(key)
    window.location.replace('/')
  }
})
let suspended
window.addEventListener('pagehide', () => { suspended = getToken() })
window.addEventListener('pageshow', event => {
  if (event.persisted && suspended !== getToken()) window.location.replace('/')
})
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => {})
}
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
