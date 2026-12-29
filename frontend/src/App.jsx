import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import AdminLayout from './components/AdminLayout'
import LandingPage from './pages/LandingPage'
import AuthPage from './pages/AuthPage'
import AppointmentRequest from './pages/AppointmentRequest'
import Dashboard from './pages/Dashboard'
import CheckIn from './pages/CheckIn'
import Express from './pages/Express'
import Analysis from './pages/Analysis'
import Support from './pages/Support'
import MindbridgeVibes from './pages/MindbridgeVibes'
import CampusConnect from './pages/CampusConnect'
import Progress from './pages/Progress'
import Institution from './pages/Institution'
import Counsellor from './pages/Counsellor'
import Clubs from './pages/Clubs'
import { AppProvider } from './context/AppContext'
import { useApp } from './context/AppContext'
import Toast from './components/Toast'

function portalHome(role) {
  if (role === 'admin') return '/institution'
  if (role === 'counselor') return '/counsellor'
  if (role === 'clubs') return '/clubs/dashboard'
  return '/dashboard'
}

function portalLogin(role) {
  if (role === 'admin') return '/admin/login'
  if (role === 'counselor') return '/counsellor/login'
  if (role === 'clubs') return '/clubs/login'
  return '/login'
}

function ProtectedRoute({ role, children }) {
  const { state } = useApp()
  const location = useLocation()
  if (!state.session) {
    return <Navigate to={portalLogin(role)} replace state={{ from: location }} />
  }
  if (state.session.user?.role !== role) {
    return <Navigate to={portalHome(state.session.user?.role)} replace />
  }
  return children
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <Toast />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<AuthPage />} />
          <Route path="/admin/login" element={<AuthPage role="admin" />} />
          <Route path="/counsellor/login" element={<AuthPage role="counselor" />} />
          <Route path="/clubs/login" element={<AuthPage role="clubs" />} />
          <Route element={<ProtectedRoute role="student"><AppLayout /></ProtectedRoute>}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/checkin" element={<CheckIn />} />
            <Route path="/express" element={<Express />} />
            <Route path="/analysis" element={<Analysis />} />
            <Route path="/support" element={<Support />} />
            <Route path="/vibes" element={<MindbridgeVibes />} />
            <Route path="/campus-connect" element={<CampusConnect />} />
            <Route path="/progress" element={<Progress />} />
            <Route path="/appointments" element={<AppointmentRequest />} />
          </Route>
          <Route element={<ProtectedRoute role="admin"><AdminLayout /></ProtectedRoute>}>
            <Route path="/institution" element={<Institution />} />
            <Route path="/admin" element={<Navigate to="/institution" replace />} />
          </Route>
          <Route element={<ProtectedRoute role="counselor"><AdminLayout /></ProtectedRoute>}>
            <Route path="/counsellor" element={<Counsellor />} />
          </Route>
          <Route element={<ProtectedRoute role="clubs"><AdminLayout /></ProtectedRoute>}>
            <Route path="/clubs/dashboard" element={<Clubs />} />
            <Route path="/clubs" element={<Navigate to="/clubs/dashboard" replace />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppProvider>
    </BrowserRouter>
  )
}
