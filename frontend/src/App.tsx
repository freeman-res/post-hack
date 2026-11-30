import { Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute, RoleGuard } from '@/auth/guards'
import { useAuth } from '@/auth/AuthContext'
import { homePathFor } from '@/auth/roles'
import MainLayout from '@/layouts/MainLayout'
import LoginPage from '@/pages/LoginPage'
import NotFoundPage from '@/pages/NotFoundPage'
import { appRoutes } from '@/routes'

function HomeRedirect() {
  const { user } = useAuth()
  return <Navigate to={user ? homePathFor(user.role) : '/login'} replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute><MainLayout /></ProtectedRoute>}>
        <Route index element={<HomeRedirect />} />
        {appRoutes.map((r) => (
          <Route key={r.path} path={r.path} element={<RoleGuard roles={r.roles}>{r.element}</RoleGuard>} />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
