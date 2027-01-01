import { createRoot } from 'react-dom/client'
import { initialController, reference } from './engine/controllers'

const state = initialController(reference, 'adaptive')
createRoot(document.getElementById('root')!).render(
  <main style={{ fontFamily: 'system-ui', padding: '4rem' }}>
    <h1>Gridline</h1>
    <h2>Controller register</h2>
    <p>
      {reference.states[state.phase].name} · Q {state.q} · D {state.d}
    </p>
  </main>,
)
