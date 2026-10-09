import React from 'react'
import ReactDOM from 'react-dom/client'

class ErrorBoundary extends React.Component {
  state = { error: null }
  static getDerivedStateFromError(e) { return { error: e } }
  render() {
    if (this.state.error) {
      return React.createElement('div', {
        style: { padding: 32, background: '#111', color: '#fff', minHeight: '100vh', fontFamily: 'monospace' }
      },
        React.createElement('h2', { style: { color: '#f87171', marginBottom: 16 } }, '⚠ Crash: ' + this.state.error.message),
        React.createElement('pre', { style: { color: '#fca5a5', whiteSpace: 'pre-wrap' } }, this.state.error.stack)
      )
    }
    return this.props.children
  }
}

// Dynamically import App and CSS after ErrorBoundary is ready
async function bootstrap() {
  try {
    await import('./index.css')
  } catch(e) {
    console.warn('CSS import failed:', e)
  }
  
  let AppComponent
  try {
    const mod = await import('./App.jsx')
    AppComponent = mod.default
  } catch(e) {
    console.error('App import failed:', e)
    ReactDOM.createRoot(document.getElementById('root')).render(
      React.createElement('div', {
        style: { padding: 32, background: '#111', color: '#fff', minHeight: '100vh', fontFamily: 'monospace' }
      },
        React.createElement('h2', { style: { color: '#f87171' } }, '⚠ Failed to load App'),
        React.createElement('pre', { style: { color: '#fca5a5' } }, e.message + '\n' + e.stack)
      )
    )
    return
  }

  ReactDOM.createRoot(document.getElementById('root')).render(
    React.createElement(ErrorBoundary, null,
      React.createElement(
        React.Suspense,
        { fallback: React.createElement('div', {
          style: { display: 'flex', alignItems: 'center', justifyContent: 'center',
                   minHeight: '100vh', background: '#0f172a', color: '#94a3b8',
                   fontFamily: 'sans-serif', fontSize: 16 }
        }, 'Loading ContextCode AI...') },
        React.createElement(AppComponent)
      )
    )
  )
}

bootstrap()
