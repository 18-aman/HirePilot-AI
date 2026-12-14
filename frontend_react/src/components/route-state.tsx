import { Component } from 'react'
import type { ReactNode } from 'react'

export function RouteLoading() {
  return <div className="panel state route-state" role="status">
    <div className="skeleton" aria-hidden="true"><span /><span /><span /></div>
    <span>Loading page…</span>
  </div>
}

export class RouteErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() { return { failed: true } }

  render() {
    if (!this.state.failed) return this.props.children
    return <main className="panel state route-state">
      <h1 role="alert">This page could not load</h1>
      <button className="button secondary" type="button" onClick={() => window.location.reload()}>Reload page</button>
    </main>
  }
}
