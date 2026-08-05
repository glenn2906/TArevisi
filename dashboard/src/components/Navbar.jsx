import { useState, useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Droplet } from 'lucide-react'

export default function Navbar() {
  const location = useLocation()
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10)
    window.addEventListener('scroll', onScroll)
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const isActive = (path) => location.pathname === path

  return (
    <nav className={`fixed top-0 w-full z-50 transition-all duration-300 border-b border-outline-variant ${scrolled ? 'bg-surface-container-lowest/80 backdrop-blur-md shadow-level-1' : 'bg-surface-container-lowest'}`}>
      <div className="max-w-[1440px] mx-auto px-4 md:px-6 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2 text-primary-container font-semibold text-lg">
          <Droplet className="w-6 h-6 fill-current" />
          <span className="text-secondary font-bold">Smart Water</span>
        </Link>
        <div className="flex items-center gap-6">
          <Link to="/" className={`text-label-md transition-colors ${isActive('/') ? 'text-primary font-semibold' : 'text-secondary hover:text-primary'}`}>Beranda</Link>
          <Link to="/dashboard" className={`text-label-md transition-colors ${isActive('/dashboard') ? 'text-primary font-semibold' : 'text-secondary hover:text-primary'}`}>Dashboard</Link>
          <Link to="/about" className={`text-label-md transition-colors ${isActive('/about') ? 'text-primary font-semibold' : 'text-secondary hover:text-primary'}`}>Tentang</Link>
        </div>
      </div>
    </nav>
  )
}
