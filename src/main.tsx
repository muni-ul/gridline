import { createRoot } from 'react-dom/client'
import '@fontsource/ibm-plex-mono/latin-500.css'
import './ui/style.css'
import { App } from './ui/App'

createRoot(document.getElementById('root')!).render(<App />)
