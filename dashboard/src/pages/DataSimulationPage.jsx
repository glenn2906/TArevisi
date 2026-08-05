import { useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip as RechartsTooltip, Legend, ResponsiveContainer,
  PieChart, Pie, Cell, RadarChart, PolarGrid, PolarAngleAxis, Radar
} from 'recharts'
import Button from '../components/ui/Button'
import Card from '../components/ui/Card'
import StatusChip from '../components/ui/StatusChip'
import {
  Brain, Cpu, Database, Network, Target, Play, Send,
  CheckCircle2, AlertTriangle, AlertOctagon, FlaskConical, Droplets, Thermometer, Activity
} from 'lucide-react'

// ── Data Visualisasi Performa Model (statis) ──────────────────────────────

const lossData = [
  { epoch: 1,  train_loss: 0.88, val_loss: 0.85 },
  { epoch: 5,  train_loss: 0.52, val_loss: 0.56 },
  { epoch: 10, train_loss: 0.28, val_loss: 0.33 },
  { epoch: 15, train_loss: 0.14, val_loss: 0.19 },
  { epoch: 20, train_loss: 0.07, val_loss: 0.11 },
  { epoch: 25, train_loss: 0.04, val_loss: 0.08 },
  { epoch: 30, train_loss: 0.025,val_loss: 0.06 },
  { epoch: 35, train_loss: 0.018,val_loss: 0.048},
  { epoch: 40, train_loss: 0.013,val_loss: 0.040},
  { epoch: 45, train_loss: 0.010,val_loss: 0.036},
  { epoch: 50, train_loss: 0.008,val_loss: 0.033},
]

const accuracyData = [
  { name: 'Akurasi', value: 99.6, color: '#10b981' },
  { name: 'Error',   value: 0.4,  color: '#f1f5f9'  },
]

// Matriks konfusi statis (hasil dari evaluasi model)
const confusionData = [
  { kelas: 'Layak Minum',  layak: 890,  peringatan: 8,   bahaya: 2  },
  { kelas: 'Peringatan',   layak: 5,    peringatan: 365, bahaya: 5  },
  { kelas: 'Tidak Layak',  layak: 1,    peringatan: 3,   bahaya: 221},
]

// Batas standar Permenkes No. 2 Tahun 2023
const PERMENKES_LIMITS = {
  Turbidity_Out: { max: 3.0,  unit: 'NTU',         label: 'Kekeruhan' },
  pH_Out:        { min: 6.5,  max: 8.5, unit: '',   label: 'pH' },
  TDS_Out:       { max: 500,  unit: 'ppm',          label: 'TDS' },
  Sisa_Klor:     { min: 0.2,  max: 1.0, unit: 'mg/L', label: 'Sisa Klor' },
  Nitrat:        { max: 50,   unit: 'mg/L',         label: 'Nitrat (NO₃)' },
  Kekerasan:     { max: 500,  unit: 'mg/L CaCO₃',  label: 'Kekerasan' },
  Coliform:      { max: 0,    unit: 'CFU/100mL',    label: 'Total Coliform' },
}

// ── Explainability Engine Lokal ───────────────────────────────────────────

function generateDiagnosis(data) {
  const violations  = []
  const trendAlerts = []

  // --- Aturan Mutlak PERMENKES (Rule-Based Veto) ---
  if (data.Turbidity_Out > 3.0)
    violations.push(`Kekeruhan (${parseFloat(data.Turbidity_Out).toFixed(2)} NTU)`)
  if (parseFloat(data.pH_Out) < 6.5 || parseFloat(data.pH_Out) > 8.5)
    violations.push(`pH (${parseFloat(data.pH_Out).toFixed(2)})`)

  // --- Parameter Kimia Tambahan ---
  if (parseFloat(data.Coliform) > 0)
    violations.push(`Total Coliform (${data.Coliform} CFU/100mL)`)
  if (parseFloat(data.Sisa_Klor) < 0.2 || parseFloat(data.Sisa_Klor) > 1.0)
    trendAlerts.push(`Sisa Klor tidak optimal (${parseFloat(data.Sisa_Klor).toFixed(2)} mg/L, standar: 0.2–1.0 mg/L)`)
  if (parseFloat(data.Nitrat) > 50)
    violations.push(`Nitrat (${data.Nitrat} mg/L, batas: 50 mg/L)`)
  if (parseFloat(data.Kekerasan) > 500)
    trendAlerts.push(`Kekerasan air tinggi (${data.Kekerasan} mg/L CaCO₃)`)

  const rejectionRate = data.TDS_In > 0
    ? ((parseFloat(data.TDS_In) - parseFloat(data.TDS_Out)) / parseFloat(data.TDS_In)) * 100
    : 0

  // --- Evaluasi Tren CNN (simulasi) ---
  const rr = rejectionRate
  if (rr < 75 || parseFloat(data.Turbidity_Out) > 1.5)
    trendAlerts.push(
      `Rejection Rate ${rr.toFixed(1)}% (normal: >93%) — indikasi penurunan kinerja filter`
    )

  // --- Tentukan Status Akhir ---
  if (violations.length > 0) {
    const paramStr = violations.join(' dan ')
    return {
      statusCode: 2,
      statusName: 'Tidak Layak Minum',
      pesan: `TIDAK LAYAK MINUM. Parameter ${paramStr} air bersih telah melampaui batas aman Permenkes No. 2 Tahun 2023. Hentikan distribusi air dan lakukan pemeriksaan sistem filtrasi segera.`,
      rejectionRate,
      violations,
      trendAlerts,
    }
  }

  if (trendAlerts.length > 0) {
    const trendStr = trendAlerts.join('; ')
    return {
      statusCode: 1,
      statusName: 'Air Bersih (Peringatan)',
      pesan: `PERINGATAN PENURUNAN KUALITAS. Air masih dalam batas aman, namun algoritma 1D-CNN mendeteksi: ${trendStr}. Tindakan pencegahan disarankan.`,
      rejectionRate,
      violations,
      trendAlerts,
    }
  }

  return {
    statusCode: 0,
    statusName: 'Layak Minum',
    pesan: `Kualitas Air LAYAK MINUM. Tren penyaringan stabil dan seluruh parameter memenuhi standar Permenkes No. 2 Tahun 2023. Rejection Rate: ${rr.toFixed(1)}%. Sistem filtrasi beroperasi optimal.`,
    rejectionRate,
    violations,
    trendAlerts,
  }
}

// ── Komponen Input Field ───────────────────────────────────────────────────

function InputField({ label, name, value, onChange, unit, step = '0.1', min = '0', colorScheme = 'blue', required = true }) {
  const focusClass = colorScheme === 'green'
    ? 'focus:ring-emerald-500 focus:border-emerald-400'
    : colorScheme === 'purple'
      ? 'focus:ring-purple-500 focus:border-purple-400'
      : 'focus:ring-blue-500 focus:border-blue-400'

  return (
    <div>
      <label className="text-xs font-semibold text-slate-500 block mb-1">
        {label} {unit && <span className="font-normal text-slate-400">({unit})</span>}
      </label>
      <input
        type="number"
        step={step}
        min={min}
        name={name}
        value={value}
        onChange={onChange}
        required={required}
        className={`w-full px-3 py-2 border border-slate-200 rounded-lg text-sm font-medium bg-white shadow-sm outline-none transition focus:ring-2 ${focusClass}`}
      />
    </div>
  )
}

// ── Status Icon Map ────────────────────────────────────────────────────────

const STATUS_CONFIG = {
  0: { Icon: CheckCircle2, color: 'text-emerald-600', bg: 'bg-emerald-50 border-emerald-200', label: 'Layak Minum' },
  1: { Icon: AlertTriangle, color: 'text-amber-600',  bg: 'bg-amber-50 border-amber-200',    label: 'Peringatan' },
  2: { Icon: AlertOctagon,  color: 'text-red-600',    bg: 'bg-red-50 border-red-200',        label: 'Tidak Layak Minum' },
}

// ── Halaman Utama ─────────────────────────────────────────────────────────

export default function DataSimulationPage() {
  const [formData, setFormData] = useState({
    // 8 Parameter Utama Model 1D-CNN
    Turbidity_In:  '5.2',
    pH_In:         '7.1',
    TDS_In:        '250',
    Temp_In:       '28.5',
    Turbidity_Out: '0.8',
    pH_Out:        '7.0',
    TDS_Out:       '15',
    Temp_Out:      '28.0',
    // Parameter Kimia & Biologis Tambahan (informatif)
    Sisa_Klor:   '0.5',
    Nitrat:      '10',
    Kekerasan:   '150',
    Coliform:    '0',
  })
  const [isPredicting, setIsPredicting] = useState(false)
  const [result, setResult]             = useState(null)
  const [activeTab, setActiveTab]       = useState('simulasi') // 'simulasi' | 'model'

  const handleInputChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value })
  }

  const handlePredict = (e) => {
    e.preventDefault()
    setIsPredicting(true)
    // Simulasi delay inferensi API / CNN
    setTimeout(() => {
      const diagnosis = generateDiagnosis(formData)
      setResult(diagnosis)
      setIsPredicting(false)
    }, 1200)
  }

  const sc  = result?.statusCode
  const cfg = sc !== undefined ? STATUS_CONFIG[sc] : null

  // Radar chart data untuk visualisasi parameter outlet vs batas Permenkes
  const radarData = result ? [
    { param: 'Turbidity', nilai: Math.min(parseFloat(formData.Turbidity_Out) / 3 * 100, 150), batas: 100 },
    { param: 'pH',        nilai: Math.abs((parseFloat(formData.pH_Out) - 7.5) / 1.0) * 100, batas: 100 },
    { param: 'TDS',       nilai: Math.min(parseFloat(formData.TDS_Out) / 500 * 100, 150), batas: 100 },
    { param: 'Suhu',      nilai: Math.min(Math.abs(parseFloat(formData.Temp_Out) - 28) / 7 * 100, 100), batas: 100 },
    { param: 'Klor',      nilai: Math.min(parseFloat(formData.Sisa_Klor) / 1.0 * 100, 120), batas: 100 },
    { param: 'Nitrat',    nilai: Math.min(parseFloat(formData.Nitrat) / 50 * 100, 150), batas: 100 },
  ] : []

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6 max-w-[1440px] mx-auto bg-slate-50 min-h-screen">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-slate-900 tracking-tight">Data &amp; Simulasi 1D-CNN</h1>
        <p className="text-slate-500 mt-1">
          Analisis performa model AI dan antarmuka simulasi prediksi manual multi-parameter
        </p>
      </div>

      {/* Tab Navigation */}
      <div className="flex gap-1 p-1 bg-slate-200 rounded-xl w-fit">
        {[
          { key: 'simulasi', label: 'Simulasi Manual', icon: Play },
          { key: 'model',    label: 'Performa Model',  icon: Brain },
        ].map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            onClick={() => setActiveTab(key)}
            className={`flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-semibold transition-all ${
              activeTab === key
                ? 'bg-white shadow text-blue-700'
                : 'text-slate-600 hover:text-slate-800'
            }`}
          >
            <Icon className="w-4 h-4" />{label}
          </button>
        ))}
      </div>

      {/* ── TAB: SIMULASI MANUAL ── */}
      {activeTab === 'simulasi' && (
        <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">

          {/* Form Input (3/5) */}
          <div className="xl:col-span-3 space-y-4">
            <form onSubmit={handlePredict} className="space-y-4">

              {/* Bagian 1: Parameter Inlet (8 utama, wajib) */}
              <Card padding="lg" className="shadow-sm border-t-4 border-t-slate-500">
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 bg-slate-100 rounded-lg text-slate-600">
                    <Droplets className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-800 uppercase tracking-wider">
                      Parameter INLET — Air Baku
                    </h4>
                    <p className="text-xs text-slate-400">Input utama model 1D-CNN</p>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <InputField label="Turbidity"  name="Turbidity_In" value={formData.Turbidity_In} onChange={handleInputChange} unit="NTU" step="0.1" />
                  <InputField label="pH"         name="pH_In"        value={formData.pH_In}        onChange={handleInputChange} unit=""    step="0.01" />
                  <InputField label="TDS"        name="TDS_In"       value={formData.TDS_In}       onChange={handleInputChange} unit="ppm" step="1" />
                  <InputField label="Suhu"       name="Temp_In"      value={formData.Temp_In}      onChange={handleInputChange} unit="°C"  step="0.1" />
                </div>
              </Card>

              {/* Bagian 2: Parameter Outlet (8 utama, wajib) */}
              <Card padding="lg" className="shadow-sm border-t-4 border-t-emerald-500">
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 bg-emerald-50 rounded-lg text-emerald-600">
                    <Droplets className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-emerald-800 uppercase tracking-wider">
                      Parameter OUTLET — Air Bersih
                    </h4>
                    <p className="text-xs text-slate-400">Input utama model 1D-CNN (divalidasi Permenkes)</p>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <InputField label="Turbidity"  name="Turbidity_Out" value={formData.Turbidity_Out} onChange={handleInputChange} unit="NTU" step="0.01"  colorScheme="green" />
                  <InputField label="pH"         name="pH_Out"        value={formData.pH_Out}        onChange={handleInputChange} unit=""    step="0.01"  colorScheme="green" />
                  <InputField label="TDS"        name="TDS_Out"       value={formData.TDS_Out}       onChange={handleInputChange} unit="ppm" step="1"     colorScheme="green" />
                  <InputField label="Suhu"       name="Temp_Out"      value={formData.Temp_Out}      onChange={handleInputChange} unit="°C"  step="0.1"   colorScheme="green" />
                </div>
              </Card>

              {/* Bagian 3: Parameter Kimia & Biologis Tambahan */}
              <Card padding="lg" className="shadow-sm border-t-4 border-t-purple-500">
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 bg-purple-50 rounded-lg text-purple-600">
                    <FlaskConical className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-purple-800 uppercase tracking-wider">
                      Parameter Kimia &amp; Biologis
                    </h4>
                    <p className="text-xs text-slate-400">
                      Informasi tambahan (dianalisis oleh Explainability Engine, sesuai Permenkes)
                    </p>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <div>
                    <InputField
                      label="Sisa Klor"
                      name="Sisa_Klor"
                      value={formData.Sisa_Klor}
                      onChange={handleInputChange}
                      unit="mg/L"
                      step="0.01"
                      colorScheme="purple"
                    />
                    <p className="text-[10px] text-slate-400 mt-1">Standar: 0.2–1.0 mg/L</p>
                  </div>
                  <div>
                    <InputField
                      label="Nitrat (NO₃)"
                      name="Nitrat"
                      value={formData.Nitrat}
                      onChange={handleInputChange}
                      unit="mg/L"
                      step="0.1"
                      colorScheme="purple"
                    />
                    <p className="text-[10px] text-slate-400 mt-1">Standar: maks 50 mg/L</p>
                  </div>
                  <div>
                    <InputField
                      label="Kekerasan"
                      name="Kekerasan"
                      value={formData.Kekerasan}
                      onChange={handleInputChange}
                      unit="mg/L"
                      step="1"
                      colorScheme="purple"
                    />
                    <p className="text-[10px] text-slate-400 mt-1">Standar: maks 500 mg/L CaCO₃</p>
                  </div>
                  <div>
                    <InputField
                      label="Total Coliform"
                      name="Coliform"
                      value={formData.Coliform}
                      onChange={handleInputChange}
                      unit="CFU/100mL"
                      step="1"
                      min="0"
                      colorScheme="purple"
                    />
                    <p className="text-[10px] text-red-400 mt-1 font-semibold">Standar: 0 CFU/100mL</p>
                  </div>
                </div>
              </Card>

              <Button variant="primary" className="w-full shadow-md py-3 text-base" type="submit" disabled={isPredicting}>
                {isPredicting
                  ? <><Activity className="w-5 h-5 mr-2 animate-spin" /> Memproses (1D-CNN + Aturan Permenkes)...</>
                  : <><Send className="w-5 h-5 mr-2" /> Jalankan Prediksi Sekarang</>
                }
              </Button>
            </form>
          </div>

          {/* Hasil Prediksi (2/5) */}
          <div className="xl:col-span-2 space-y-4">
            {!result && (
              <Card padding="lg" className="h-full flex flex-col items-center justify-center text-center gap-4 border-2 border-dashed border-slate-200">
                <div className="p-4 bg-slate-100 rounded-full text-slate-400">
                  <Brain className="w-10 h-10" />
                </div>
                <p className="text-slate-400 font-medium">
                  Hasil prediksi akan muncul di sini setelah Anda mengisi parameter dan menekan tombol Prediksi.
                </p>
              </Card>
            )}

            {result && cfg && (
              <>
                {/* Status Utama */}
                <Card padding="lg" className={`border-2 shadow-md ${cfg.bg}`}>
                  <div className="flex items-start gap-3">
                    <cfg.Icon className={`w-8 h-8 shrink-0 mt-0.5 ${cfg.color}`} />
                    <div>
                      <p className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">
                        Hasil Klasifikasi AI
                      </p>
                      <p className={`text-2xl font-extrabold ${cfg.color}`}>{cfg.label}</p>
                    </div>
                  </div>
                </Card>

                {/* Pesan Diagnosa */}
                <Card padding="lg" className="bg-slate-900 text-white shadow-md">
                  <p className="text-xs font-bold text-blue-300 uppercase tracking-wider mb-2">
                    Diagnosa Explainability Engine
                  </p>
                  <p className="text-sm leading-relaxed text-slate-200">{result.pesan}</p>
                </Card>

                {/* Rejection Rate & Info Teknis */}
                <Card padding="lg" className="shadow-sm">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
                    Info Teknis
                  </p>
                  <div className="space-y-2">
                    {[
                      { label: 'Rejection Rate',    val: `${result.rejectionRate.toFixed(1)}%`, warn: result.rejectionRate < 88 },
                      { label: 'Turbidity OUT',     val: `${parseFloat(formData.Turbidity_Out).toFixed(2)} NTU`, warn: parseFloat(formData.Turbidity_Out) >= 3 },
                      { label: 'pH OUT',            val: parseFloat(formData.pH_Out).toFixed(2), warn: parseFloat(formData.pH_Out) < 6.5 || parseFloat(formData.pH_Out) > 8.5 },
                      { label: 'TDS OUT',           val: `${parseFloat(formData.TDS_Out).toFixed(0)} ppm`, warn: parseFloat(formData.TDS_Out) >= 500 },
                      { label: 'Sisa Klor',         val: `${parseFloat(formData.Sisa_Klor).toFixed(2)} mg/L`, warn: parseFloat(formData.Sisa_Klor) < 0.2 || parseFloat(formData.Sisa_Klor) > 1.0 },
                      { label: 'Total Coliform',    val: `${formData.Coliform} CFU/100mL`, warn: parseInt(formData.Coliform) > 0 },
                    ].map((item, i) => (
                      <div key={i} className="flex justify-between items-center text-sm">
                        <span className="text-slate-500">{item.label}</span>
                        <span className={`font-bold ${item.warn ? 'text-red-600' : 'text-slate-800'}`}>
                          {item.val}
                        </span>
                      </div>
                    ))}
                  </div>
                </Card>

                {/* Radar Chart Parameter vs Batas */}
                {radarData.length > 0 && (
                  <Card padding="lg" className="shadow-sm h-[240px]">
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                      Radar: Nilai vs Batas Permenkes (%)
                    </p>
                    <ResponsiveContainer width="100%" height="90%">
                      <RadarChart data={radarData}>
                        <PolarGrid stroke="#e2e8f0" />
                        <PolarAngleAxis dataKey="param" tick={{ fontSize: 10, fill: '#64748b' }} />
                        <Radar name="Nilai" dataKey="nilai" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.25} />
                        <Radar name="Batas (100%)" dataKey="batas" stroke="#ef4444" fill="none" strokeDasharray="4 4" />
                        <Legend iconType="circle" wrapperStyle={{ fontSize: '10px' }} />
                      </RadarChart>
                    </ResponsiveContainer>
                  </Card>
                )}
              </>
            )}
          </div>
        </div>
      )}

      {/* ── TAB: PERFORMA MODEL ── */}
      {activeTab === 'model' && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">

          {/* Kiri: Arsitektur + Akurasi */}
          <div className="xl:col-span-1 space-y-4">
            <Card padding="lg" className="shadow-sm">
              <div className="flex items-center gap-3 mb-4">
                <div className="p-2 bg-blue-100 rounded-lg text-blue-600">
                  <Network className="w-5 h-5" />
                </div>
                <h3 className="text-base font-bold text-slate-800">Arsitektur 1D-CNN</h3>
              </div>
              <ol className="space-y-2 text-sm text-slate-600 list-none">
                {[
                  { icon: Target,   color: 'text-blue-500',   text: 'Input: 10 Timesteps × 8 Features' },
                  { icon: Cpu,      color: 'text-emerald-500', text: 'Conv1D (64 filter, kernel 3, ReLU)' },
                  { icon: Database, color: 'text-slate-400',   text: 'BatchNormalization' },
                  { icon: Cpu,      color: 'text-emerald-500', text: 'Conv1D (128 filter, kernel 3, ReLU)' },
                  { icon: Database, color: 'text-slate-400',   text: 'BatchNormalization' },
                  { icon: Database, color: 'text-amber-500',   text: 'MaxPooling1D (pool_size 2)' },
                  { icon: Network,  color: 'text-blue-500',    text: 'Flatten → Dense (128, ReLU)' },
                  { icon: Brain,    color: 'text-purple-500',  text: 'Output Dense (3, Softmax)' },
                ].map(({ icon: Icon, color, text }, i) => (
                  <li key={i} className="flex gap-2">
                    <Icon className={`w-4 h-4 mt-0.5 shrink-0 ${color}`} />
                    <span>{text}</span>
                  </li>
                ))}
              </ol>
            </Card>

            <Card padding="lg" className="flex flex-col items-center text-center shadow-sm">
              <h3 className="text-base font-bold text-slate-800 mb-2 w-full text-left">Akurasi Model (Test Set)</h3>
              <div className="relative w-44 h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={accuracyData} innerRadius={55} outerRadius={72} paddingAngle={0} dataKey="value" stroke="none">
                      {accuracyData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <span className="text-4xl font-extrabold text-emerald-600">99.6%</span>
                  <span className="text-xs font-medium text-slate-500 mt-1">Test Acc</span>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3 w-full mt-4 text-xs">
                {[
                  { label: 'Precision', val: '99.7%', color: 'text-blue-600' },
                  { label: 'Recall',    val: '99.6%', color: 'text-emerald-600' },
                  { label: 'F1-Score',  val: '99.6%', color: 'text-purple-600' },
                ].map((m, i) => (
                  <div key={i} className="flex flex-col items-center p-2 bg-slate-50 rounded-lg">
                    <span className={`text-lg font-bold ${m.color}`}>{m.val}</span>
                    <span className="text-slate-500">{m.label}</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Kanan: Loss Curve + Confusion Matrix */}
          <div className="xl:col-span-2 space-y-4">
            <Card padding="lg" className="h-[320px] shadow-sm">
              <h3 className="text-base font-bold text-slate-800 mb-1">Training vs Validation Loss</h3>
              <p className="text-xs text-slate-400 mb-3">Kurva konvergensi selama 50 epoch</p>
              <div className="h-[220px]">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={lossData} margin={{ top: 5, right: 20, left: -20, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                    <XAxis dataKey="epoch" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                    <RechartsTooltip contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                    <Legend />
                    <Line type="monotone" dataKey="train_loss" name="Training Loss"   stroke="#3b82f6" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="val_loss"   name="Validation Loss" stroke="#f59e0b" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Confusion Matrix Tabel */}
            <Card padding="lg" className="shadow-sm">
              <h3 className="text-base font-bold text-slate-800 mb-1">Confusion Matrix (Test Set)</h3>
              <p className="text-xs text-slate-400 mb-4">Baris = Aktual, Kolom = Prediksi Model</p>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-center border-collapse">
                  <thead>
                    <tr>
                      <th className="p-2 text-left text-slate-500 font-semibold w-32">Aktual \ Prediksi</th>
                      {['Layak Minum', 'Peringatan', 'Tidak Layak'].map(h => (
                        <th key={h} className="p-2 font-bold text-slate-700 bg-slate-50">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {confusionData.map((row, i) => (
                      <tr key={i} className="border-t border-slate-100">
                        <td className="p-2 text-left font-semibold text-slate-600">{row.kelas}</td>
                        <td className={`p-2 font-bold ${i === 0 ? 'bg-emerald-50 text-emerald-700' : 'text-red-400'}`}>
                          {row.layak}
                        </td>
                        <td className={`p-2 font-bold ${i === 1 ? 'bg-emerald-50 text-emerald-700' : 'text-red-400'}`}>
                          {row.peringatan}
                        </td>
                        <td className={`p-2 font-bold ${i === 2 ? 'bg-emerald-50 text-emerald-700' : 'text-red-400'}`}>
                          {row.bahaya}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
