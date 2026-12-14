import { Navigate, Outlet } from 'react-router'
import { AuthProvider, useAuth } from '../features/auth'
export { WorkspaceLayout } from '../layouts/workspace'

export function RecruiterRoutes() {
  return <AuthProvider><Outlet /></AuthProvider>
}

export function Protected() {
  return useAuth().token ? <Outlet /> : <Navigate replace to="/login" />
}
