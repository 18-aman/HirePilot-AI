import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { recruiterApi } from '../services/api'

const storageKey = 'hirepilot.recruiter.session'

export function expiresAt(token: string): number | null {
  try {
    const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const data: unknown = JSON.parse(atob(payload))
    return typeof data === 'object' && data && 'exp' in data && typeof data.exp === 'number'
      && Number.isFinite(data.exp) ? data.exp * 1000 : null
  } catch {
    return null
  }
}

function restored() {
  try {
    const value = sessionStorage.getItem(storageKey)
    if (value && (expiresAt(value) ?? 0) > Date.now()) return { token: value, expired: false }
    sessionStorage.removeItem(storageKey)
    return { token: null, expired: Boolean(value) }
  } catch {
    return { token: null, expired: false }
  }
}

const Context = createContext<{
  token: string | null
  expired: boolean
  signIn: (token: string) => void
  signOut: () => void
  api: ReturnType<typeof recruiterApi> | null
} | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient()
  const [session, setSession] = useState(restored)
  const latest = useRef(session.token)
  const change = useCallback((value: string | null, expired: boolean) => {
    latest.current = value
    client.clear()
    try {
      if (value) sessionStorage.setItem(storageKey, value)
      else sessionStorage.removeItem(storageKey)
    } catch { /* Allow a memory-only session when storage is unavailable. */ }
    setSession({ token: value, expired })
  }, [client])

  useEffect(() => {
    const value = session.token
    if (!value) return
    const deadline = expiresAt(value)
    if (deadline === null) return
    const check = () => {
      if (latest.current === value && Date.now() >= deadline) change(null, true)
    }
    const timer = window.setTimeout(check, Math.max(0, deadline - Date.now()))
    window.addEventListener('focus', check)
    return () => {
      window.clearTimeout(timer)
      window.removeEventListener('focus', check)
    }
  }, [session.token, change])

  const api = useMemo(() => {
    const value = session.token
    return value ? recruiterApi(value, () => {
      if (latest.current === value) change(null, true)
    }) : null
  }, [session.token, change])

  return <Context.Provider value={{
    ...session, api, signIn: (value) => change(value, false), signOut: () => change(null, false),
  }}>{children}</Context.Provider>
}

export function useAuth() {
  const context = useContext(Context)
  if (!context) throw new Error('Missing AuthProvider')
  return context
}
