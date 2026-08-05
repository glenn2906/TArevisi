import Card from '../components/ui/Card'
import StatusChip from '../components/ui/StatusChip'
import { FileText, Cpu, Settings, Target, Layers, User, BookOpen, Activity } from 'lucide-react'

export default function AboutPage() {
  return (
    <div className="p-4 md:p-6 lg:p-8 flex flex-col max-w-[1440px] mx-auto space-y-6">
      <div className="text-left mb-6">
        <h1 className="text-headline-lg text-on-surface mb-2">Tentang Proyek & Dokumentasi</h1>
        <p className="text-body-lg text-secondary">
          Informasi teknis, profil pengembang, dan landasan teori sistem EWS
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Kolom Kiri */}
        <div className="lg:col-span-2 space-y-6">
          {/* Latar Belakang & Profil */}
          <Card padding="lg" className="border-t-4 border-t-primary">
            <div className="flex items-center gap-4 mb-6">
              <div className="w-16 h-16 rounded-full bg-primary-fixed flex items-center justify-center">
                <User className="w-8 h-8 text-primary" />
              </div>
              <div>
                <h2 className="text-headline-md text-on-surface">Profil Pengembang</h2>
                <p className="text-body-md text-secondary">Mahasiswa D4 Teknik Informatika</p>
              </div>
            </div>
            <div className="space-y-4 text-body-md text-secondary">
              <p>
                Proyek ini adalah prototipe <strong>Skripsi</strong> yang berjudul <em>"Sistem Peringatan Dini (Early Warning System) Degradasi Membran Reverse Osmosis berbasis 1D-CNN"</em>.
              </p>
              <p>
                Fokus utama penelitian ini adalah menggabungkan teknologi Internet of Things (IoT) pada level sensor fisik dengan Deep Learning (1D-CNN) untuk mendeteksi dini masalah penyumbatan (fouling) pada filter air minum, sebelum kualitas air menjadi berbahaya bagi kesehatan konsumen.
              </p>
            </div>
          </Card>

          {/* Workflow Sistem */}
          <Card padding="lg">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-2 bg-blue-100 rounded-lg"><Layers className="w-5 h-5 text-blue-600" /></div>
              <h3 className="text-headline-md text-on-surface">Workflow Sistem Integrasi</h3>
            </div>
            
            <div className="relative border-l-2 border-outline-variant ml-4 space-y-8 pb-4">
              <div className="relative pl-6">
                <div className="absolute w-4 h-4 bg-blue-500 rounded-full -left-[9px] top-1"></div>
                <h4 className="text-label-lg font-semibold text-on-surface">1. Sensor IoT (Fisik/Simulasi)</h4>
                <p className="text-body-sm text-secondary mt-1">
                  Membaca 8 parameter air secara real-time: 4 parameter di jalur Inlet (Kekeruhan, pH, TDS, Suhu) dan 4 di Outlet. Data dikirim per detik.
                </p>
              </div>
              <div className="relative pl-6">
                <div className="absolute w-4 h-4 bg-amber-500 rounded-full -left-[9px] top-1"></div>
                <h4 className="text-label-lg font-semibold text-on-surface">2. Backend FastAPI (Buffer & Preprocessing)</h4>
                <p className="text-body-sm text-secondary mt-1">
                  Menerima data via REST API. Data dinormalisasi (Min-Max Scaler) dan dikumpulkan dalam <em>sliding window</em> sebanyak 10 timesteps berurutan.
                </p>
              </div>
              <div className="relative pl-6">
                <div className="absolute w-4 h-4 bg-purple-500 rounded-full -left-[9px] top-1"></div>
                <h4 className="text-label-lg font-semibold text-on-surface">3. AI Model (1D-CNN Inference)</h4>
                <p className="text-body-sm text-secondary mt-1">
                  Model 1D-CNN menerima matrix (10, 8) lalu memprediksi kelas degradasi membran (Normal, Peringatan, atau Bahaya).
                </p>
              </div>
              <div className="relative pl-6">
                <div className="absolute w-4 h-4 bg-emerald-500 rounded-full -left-[9px] top-1"></div>
                <h4 className="text-label-lg font-semibold text-on-surface">4. Frontend Dashboard (React & Vite)</h4>
                <p className="text-body-sm text-secondary mt-1">
                  Menampilkan hasil inferensi secara visual melalui grafik real-time (Recharts) dan UI modern (Tailwind CSS) agar mudah dipantau oleh operator depot.
                </p>
              </div>
            </div>
          </Card>

          {/* Logika Fouling */}
          <Card padding="lg">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-2 bg-amber-100 rounded-lg"><Activity className="w-5 h-5 text-amber-600" /></div>
              <h3 className="text-headline-md text-on-surface">Logika Deteksi Fouling Membran</h3>
            </div>
            <p className="text-body-md text-secondary mb-4">
              Fouling adalah penyumbatan pori-pori membran RO oleh partikel tersuspensi, mineral, atau bio-film. Logika pendeteksian didasarkan pada perbandingan performa Inlet dan Outlet (Rejection Rate):
            </p>
            <div className="bg-surface-bright border border-outline-variant rounded-lg p-4 font-mono text-sm mb-4 text-on-surface">
              Rejection Rate (%) = ((TDS Inlet - TDS Outlet) / TDS Inlet) * 100
            </div>
            <ul className="list-disc pl-5 space-y-2 text-body-sm text-secondary">
              <li>Jika <strong>Rejection Rate &gt; 90%</strong>: Membran berfungsi sangat baik (Normal).</li>
              <li>Jika <strong>Rejection Rate turun ke 75% - 85%</strong>: Terjadi penumpukan kotoran, efisiensi menurun. AI mendeteksi tren ini sebagai <em>Indikasi Fouling (Peringatan)</em>.</li>
              <li>Jika <strong>Turbidity Outlet naik signifikan</strong>: Pori-pori robek atau kotoran lolos. Status berubah menjadi <em>Bahaya</em>.</li>
            </ul>
          </Card>
        </div>

        {/* Kolom Kanan */}
        <div className="space-y-6">
          {/* PERMENKES Table */}
          <Card padding="lg" className="border-t-4 border-t-emerald-500">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-emerald-100 rounded-lg"><BookOpen className="w-5 h-5 text-emerald-600" /></div>
              <h3 className="text-headline-md text-on-surface">Aturan Mutlak PERMENKES</h3>
            </div>
            <p className="text-body-sm text-secondary mb-4">
              Sistem menggunakan <em>Rule-Engine</em> berbasis <strong>PERMENKES No. 2 Tahun 2023</strong> untuk memastikan mutu air baku dan air minum aman dikonsumsi.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-body-sm border-collapse">
                <thead>
                  <tr className="bg-surface border-b border-outline-variant">
                    <th className="p-2 font-semibold">Parameter</th>
                    <th className="p-2 font-semibold text-right">Batas Maksimum</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant">
                  <tr>
                    <td className="p-2 font-medium">Kekeruhan (Turbidity)</td>
                    <td className="p-2 text-right">
                      <StatusChip status="error" label="≤ 3.0 NTU" />
                    </td>
                  </tr>
                  <tr>
                    <td className="p-2 font-medium">Tingkat Asam (pH)</td>
                    <td className="p-2 text-right">
                      <StatusChip status="warning" label="6.5 - 8.5" />
                    </td>
                  </tr>
                  <tr>
                    <td className="p-2 font-medium">TDS (Zat Terlarut)</td>
                    <td className="p-2 text-right">
                      <StatusChip status="info" label="≤ 500 ppm" />
                    </td>
                  </tr>
                  <tr>
                    <td className="p-2 font-medium">Suhu (Temp)</td>
                    <td className="p-2 text-right text-secondary">
                      ± 3 °C Suhu Udara
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="text-body-xs text-secondary mt-4 bg-error-container text-on-error-container p-2 rounded">
              Catatan: Pelanggaran terhadap salah satu syarat pH, TDS, atau Turbidity Outlet akan langsung mengubah Status Air menjadi <strong>TIDAK LAYAK MINUM</strong> (Sistem Dual-Output).
            </p>
          </Card>

          {/* Teknologi */}
          <Card padding="lg">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-primary-fixed rounded-lg"><Cpu className="w-5 h-5 text-primary" /></div>
              <h3 className="text-headline-md text-on-surface">Stack Teknologi</h3>
            </div>
            <div className="flex flex-wrap gap-2">
              {['Python 3.11', 'TensorFlow', 'FastAPI', 'React.js',
                'Recharts', 'Pandas', 'Tailwind CSS', 'Vite'].map(tech => (
                  <StatusChip key={tech} status="info" label={tech} />
                ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
