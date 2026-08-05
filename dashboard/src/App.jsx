import { BrowserRouter, Routes, Route } from 'react-router-dom'
import LandingPage from './pages/LandingPage'
import Dashboard from './pages/Dashboard'
import AboutPage from './pages/AboutPage'
import InputPage from './pages/InputPage'
import HistoryPage from './pages/HistoryPage'
import LoginPage from './pages/LoginPage'
import AdminPage from './pages/AdminPage'
import MainLayout from './components/layout/MainLayout'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Landing Page tanpa Sidebar */}
        <Route path="/" element={<LandingPage />} />
        
        {/* Rute dengan Sidebar (MainLayout) */}
        <Route element={<MainLayout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/input" element={<InputPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/admin" element={<AdminPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
