import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { Droplet, LogIn, Eye, EyeOff, AlertCircle } from 'lucide-react'
import Card from '../components/ui/Card'
import Button from '../components/ui/Button'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function LoginPage() {
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPw, setShowPw]     = useState(false)
  const [error, setError]       = useState('')
  const [loading, setLoading]   = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const form = new FormData()
      form.append('username', username)
      form.append('password', password)

      const res = await fetch(`${API_URL}/api/auth/login`, {
        method: 'POST',
        body: form,
      })

      if (!res.ok) {
        const data = await res.json().catch(() => ({}))
        throw new Error(data.detail || 'Login gagal. Periksa kembali username dan password.')
      }

      const data = await res.json()
      localStorage.setItem('sw_token', data.access_token)
      localStorage.setItem('sw_user', JSON.stringify(data.user))
      navigate('/admin')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-surface flex items-center justify-center p-4">
      {/* Background decoration */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-40 -right-40 w-80 h-80 bg-primary-container/10 rounded-full blur-3xl" />
        <div className="absolute -bottom-40 -left-40 w-80 h-80 bg-tertiary-container/10 rounded-full blur-3xl" />
      </div>

      <div className="w-full max-w-md relative z-10">
        {/* Logo header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-primary-container rounded-2xl mb-4 shadow-level-2">
            <Droplet className="w-8 h-8 text-on-primary" />
          </div>
          <h1 className="text-2xl font-bold text-on-surface">Smart Water EWS</h1>
          <p className="text-secondary mt-1">Admin Panel Login</p>
        </div>

        <Card className="shadow-level-2" padding="lg">
          <form onSubmit={handleSubmit} className="space-y-5" id="login-form">
            {/* Error message */}
            {error && (
              <div className="flex items-start gap-3 p-3 bg-error-container/20 border border-error/20 rounded-lg">
                <AlertCircle className="w-5 h-5 text-error flex-shrink-0 mt-0.5" />
                <p className="text-sm text-on-error-container">{error}</p>
              </div>
            )}

            {/* Username */}
            <div>
              <label htmlFor="login-username" className="block text-label-md font-medium text-on-surface mb-1.5">
                Username
              </label>
              <input
                id="login-username"
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Masukkan username"
                required
                autoFocus
                className="w-full px-4 py-2.5 rounded-lg border border-outline-variant bg-surface-container-lowest
                           text-on-surface placeholder:text-secondary/50
                           focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary
                           transition-all"
              />
            </div>

            {/* Password */}
            <div>
              <label htmlFor="login-password" className="block text-label-md font-medium text-on-surface mb-1.5">
                Password
              </label>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPw ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Masukkan password"
                  required
                  className="w-full px-4 py-2.5 pr-12 rounded-lg border border-outline-variant bg-surface-container-lowest
                             text-on-surface placeholder:text-secondary/50
                             focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary
                             transition-all"
                />
                <button
                  type="button"
                  onClick={() => setShowPw(!showPw)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-secondary hover:text-on-surface transition-colors"
                  tabIndex={-1}
                  aria-label={showPw ? 'Sembunyikan password' : 'Tampilkan password'}
                >
                  {showPw ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                </button>
              </div>
            </div>

            {/* Submit */}
            <Button
              type="submit"
              disabled={loading || !username || !password}
              className="w-full py-2.5 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none">
                    <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" className="opacity-25" />
                    <path d="M4 12a8 8 0 018-8" stroke="currentColor" strokeWidth="3" strokeLinecap="round" className="opacity-75" />
                  </svg>
                  Masuk...
                </span>
              ) : (
                <span className="flex items-center justify-center gap-2">
                  <LogIn className="w-4 h-4" />
                  Masuk
                </span>
              )}
            </Button>
          </form>
        </Card>

        {/* Back link */}
        <div className="text-center mt-6">
          <Link
            to="/dashboard"
            className="text-sm text-secondary hover:text-primary transition-colors"
          >
            ← Kembali ke Dashboard
          </Link>
        </div>
      </div>
    </div>
  )
}
