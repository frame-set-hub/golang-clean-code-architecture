import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext'
import { ProtectedLayout } from './components/ProtectedLayout'
import { DataBrowserPage } from './pages/DataBrowserPage'
import { DataDetailPage } from './pages/DataDetailPage'
import { LoginPage } from './pages/LoginPage'
import { ProfilePage } from './pages/ProfilePage'
import { RegisterPage } from './pages/RegisterPage'

export function AppRoutes() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        <Route element={<ProtectedLayout />}>
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/data" element={<DataBrowserPage />} />
          <Route path="/data/:slug" element={<DataBrowserPage />} />
          <Route path="/data/:slug/:id" element={<DataDetailPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/data" replace />} />
      </Routes>
    </AuthProvider>
  )
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  )
}

export default App
