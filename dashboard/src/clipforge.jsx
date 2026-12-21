import { createRoot } from 'react-dom/client'
import { AuthProvider } from './contexts/AuthContext'
import ClipForge from './ClipForgeApp'
import './index.css'

if (import.meta.env.VITE_CLIPFORGE === '1') {
  createRoot(document.getElementById('root')).render(<AuthProvider><ClipForge /></AuthProvider>)
}
