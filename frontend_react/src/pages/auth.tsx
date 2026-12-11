import { ArrowRight, ClipboardCheck, ShieldCheck } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useAuth } from '../features/auth'
import { credentials } from '../types/contracts'
import type { Credentials } from '../types/contracts'
import { authenticate } from '../services/api'
import { Brand } from '../layouts/workspace'
import { Failure } from '../components/ui'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { token, expired, signIn } = useAuth()
  const navigate = useNavigate()
  const active = useRef<AbortController | null>(null)
  const [error, setError] = useState('')
  const { register, handleSubmit, formState } = useForm<Credentials>({ resolver: zodResolver(credentials) })
  useEffect(() => () => active.current?.abort(), [])
  if (token) return <Navigate to="/" replace />
  const signingIn = mode === 'login'
  async function submit(fields: Credentials) {
    if (active.current) return
    const controller = new AbortController()
    active.current = controller
    setError('')
    try {
      const result = await authenticate(mode, fields, controller.signal)
      if (!controller.signal.aborted) {
        signIn(result.access_token)
        navigate('/', { replace: true })
      }
    } catch (problem) {
      if (!controller.signal.aborted) setError(problem instanceof Error ? problem.message : 'Authentication failed.')
    } finally {
      if (active.current === controller) active.current = null
    }
  }
  return <main className="auth-layout">
    <section className="auth-main">
      <Brand />
      <div className="auth-content">
        <p className="eyebrow">Recruiter access</p>
        <h1>{signingIn ? 'Sign in to HirePilot' : 'Create a recruiter account'}</h1>
        <p className="muted">{signingIn ? 'Access your interview sessions and candidate assessments.' : 'Set up access to the recruiter workspace.'}</p>
        {expired && <div className="alert info" role="status">Your session expired. Sign in to continue.</div>}
        {error && <Failure title={signingIn ? 'Sign-in failed' : 'Registration failed'}>{error}</Failure>}
        <form onSubmit={handleSubmit(submit)} noValidate>
          <div className="field"><label htmlFor="auth-email">Work email</label>
            <input id="auth-email" type="email" autoComplete="email" aria-invalid={Boolean(formState.errors.email)}
              aria-describedby={formState.errors.email ? 'email-error' : undefined} {...register('email')} />
            {formState.errors.email && <small id="email-error" className="field-error">{formState.errors.email.message}</small>}
          </div>
          <div className="field"><label htmlFor="auth-password">Password</label>
            <input id="auth-password" type="password" autoComplete={signingIn ? 'current-password' : 'new-password'}
              aria-invalid={Boolean(formState.errors.password)}
              aria-describedby={formState.errors.password ? 'password-error' : undefined} {...register('password')} />
            {formState.errors.password && <small id="password-error" className="field-error">{formState.errors.password.message}</small>}
          </div>
          <button className="button primary full" disabled={formState.isSubmitting}>
            {formState.isSubmitting ? 'Please wait...' : signingIn ? 'Sign in' : 'Create account'} <ArrowRight size={16} aria-hidden="true" />
          </button>
        </form>
        <p className="auth-switch">{signingIn ? 'New to HirePilot?' : 'Already registered?'}{' '}
          <Link to={signingIn ? '/register' : '/login'}>{signingIn ? 'Create an account' : 'Sign in'}</Link></p>
      </div>
    </section>
    <aside className="auth-aside">
      <div className="auth-aside-content">
        <span className="auth-emblem"><ClipboardCheck size={29} aria-hidden="true" /></span>
        <h2>First-round technical interviews</h2>
        <p>Create candidate invitations, follow interview progress, and review technical assessments from one workspace.</p>
        <div className="auth-note"><ShieldCheck size={20} aria-hidden="true" /><span>Recruiter access is restricted to your interview sessions.</span></div>
      </div>
    </aside>
  </main>
}
