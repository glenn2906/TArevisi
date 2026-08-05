import { useState } from 'react'

const TOKEN_KEY = 'sw_token'
const USER_KEY  = 'sw_user'

export function useAuth() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))
  const [user,  setUser]  = useState(() => {
    try { return JSON.parse(localStorage.getItem(USER_KEY)) } catch { return null }
  })

  const login = (newToken, userData) => {
    localStorage.setItem(TOKEN_KEY, newToken)
    localStorage.setItem(USER_KEY, JSON.stringify(userData))
    setToken(newToken)
    setUser(userData)
  }

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
    setToken(null)
    setUser(null)
  }

  const authHeader = token ? { Authorization: `Bearer ${token}` } : {}
  const isAdmin    = !!token && user?.role === 'admin'

  return { token, user, isAdmin, login, logout, authHeader }
}
