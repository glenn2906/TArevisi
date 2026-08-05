import { Link } from 'react-router-dom'
import Button from '../components/ui/Button'
import Card from '../components/ui/Card'
import { Brain, Scale, LineChart, Bell, Droplet, Shield } from 'lucide-react'

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background pt-16 flex flex-col">
      {/* Hero Section */}
      <section className="flex-1 flex flex-col items-center justify-center text-center px-4 md:px-6 py-20 max-w-[1440px] mx-auto w-full">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary-fixed text-on-primary-fixed text-label-sm font-semibold mb-8">
          <span className="w-2 h-2 rounded-full bg-primary animate-pulse"></span>
          Early Warning System — Powered by AI
        </div>

        <h1 className="text-display-lg text-on-surface mb-6 max-w-4xl">
          Sistem Cerdas Pemantauan{' '}
          <span className="text-primary">Kualitas Air</span>{' '}
          Depot Minum
        </h1>

        <p className="text-body-lg text-secondary mb-10 max-w-2xl mx-auto">
          Deteksi dini fouling membran Reverse Osmosis menggunakan
          1D-CNN dan validasi otomatis berdasarkan PERMENKES 2023.
          Pantau kualitas air secara real-time dengan keakuratan 99.6%.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Link to="/dashboard">
            <Button variant="primary" className="w-full sm:w-auto h-12 px-8">
              <LineChart className="w-5 h-5 mr-2" /> Buka Dashboard
            </Button>
          </Link>
          <Link to="/about">
            <Button variant="secondary" className="w-full sm:w-auto h-12 px-8">
              📖 Pelajari Lebih Lanjut
            </Button>
          </Link>
        </div>
      </section>

      {/* Features Section */}
      <section className="bg-surface-container-lowest py-24 px-4 md:px-6">
        <div className="max-w-[1440px] mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-headline-lg text-on-surface mb-4">Mengapa Smart Water?</h2>
            <p className="text-body-lg text-secondary max-w-2xl mx-auto">
              Kombinasi kecerdasan buatan dan regulasi pemerintah untuk keamanan air minum
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            <Card padding="lg" className="hover:-translate-y-1 transition-transform duration-300">
              <div className="w-12 h-12 rounded-lg bg-primary-fixed flex items-center justify-center mb-6">
                <Brain className="w-6 h-6 text-primary" />
              </div>
              <h3 className="text-headline-md text-on-surface mb-3">1D-CNN Deep Learning</h3>
              <p className="text-body-md text-secondary">
                Model Convolutional Neural Network 1 dimensi menganalisis 10 pembacaan
                sensor berurutan untuk mendeteksi pola fouling yang tidak terlihat
                secara kasat mata.
              </p>
            </Card>

            <Card padding="lg" className="hover:-translate-y-1 transition-transform duration-300">
              <div className="w-12 h-12 rounded-lg bg-emerald-100 flex items-center justify-center mb-6">
                <Scale className="w-6 h-6 text-emerald-600" />
              </div>
              <h3 className="text-headline-md text-on-surface mb-3">Standar PERMENKES 2023</h3>
              <p className="text-body-md text-secondary">
                Validasi otomatis pH (6.5–8.5) dan kekeruhan (&le;3 NTU) sesuai
                Peraturan Menteri Kesehatan. Pelanggaran langsung menghasilkan
                status Bahaya tanpa toleransi.
              </p>
            </Card>

            <Card padding="lg" className="hover:-translate-y-1 transition-transform duration-300">
              <div className="w-12 h-12 rounded-lg bg-amber-100 flex items-center justify-center mb-6">
                <LineChart className="w-6 h-6 text-amber-600" />
              </div>
              <h3 className="text-headline-md text-on-surface mb-3">Monitoring Real-Time</h3>
              <p className="text-body-md text-secondary">
                Dashboard interaktif menampilkan 8 parameter sensor secara
                real-time dengan pembaruan setiap detik. Grafik kualitas air
                inlet dan outlet tersaji dalam visual yang intuitif.
              </p>
            </Card>

            <Card padding="lg" className="hover:-translate-y-1 transition-transform duration-300">
              <div className="w-12 h-12 rounded-lg bg-primary-fixed flex items-center justify-center mb-6">
                <Bell className="w-6 h-6 text-primary" />
              </div>
              <h3 className="text-headline-md text-on-surface mb-3">3-Level Early Warning</h3>
              <p className="text-body-md text-secondary">
                Sistem peringatan 3 tingkat: Normal (hijau), Peringatan fouling
                (kuning), dan Bahaya pelanggaran mutu (merah). Setiap status
                disertai rekomendasi tindakan.
              </p>
            </Card>

            <Card padding="lg" className="hover:-translate-y-1 transition-transform duration-300">
              <div className="w-12 h-12 rounded-lg bg-emerald-100 flex items-center justify-center mb-6">
                <Droplet className="w-6 h-6 text-emerald-600" />
              </div>
              <h3 className="text-headline-md text-on-surface mb-3">Rejection Rate Tracking</h3>
              <p className="text-body-md text-secondary">
                Pemantauan Rejection Rate membran RO secara kontinu. Penurunan
                efisiensi filtrasi dari 95% ke bawah 80% langsung terdeteksi
                sebagai indikasi fouling.
              </p>
            </Card>

            <Card padding="lg" className="hover:-translate-y-1 transition-transform duration-300">
              <div className="w-12 h-12 rounded-lg bg-amber-100 flex items-center justify-center mb-6">
                <Shield className="w-6 h-6 text-amber-600" />
              </div>
              <h3 className="text-headline-md text-on-surface mb-3">Dual Protection</h3>
              <p className="text-body-md text-secondary">
                Dua lapis perlindungan: Rule-based check sebagai garis pertahanan
                pertama, lalu inferensi CNN untuk deteksi pola anomali yang
                lebih halus dan progresif.
              </p>
            </Card>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-surface py-8 border-t border-outline-variant text-center">
        <p className="text-body-sm text-secondary font-medium">© 2026 Smart Water — Skripsi D4 Teknik Informatika</p>
        <p className="text-body-sm text-tertiary mt-1">
          Implementasi Logika Kontrol dan Otomasi Sistem Pengelolaan Depot Air Minum
          Menggunakan Metode CNN
        </p>
      </footer>
    </div>
  )
}
