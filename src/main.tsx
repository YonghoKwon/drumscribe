import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import 'wanted-sans/fonts/webfonts/variable/split/WantedSansVariable.css'
import '@fontsource-variable/anybody/wdth.css'
import './styles/tokens.css'
import './styles/app.css'
import './styles/practice.css'
import { App } from './App'

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
