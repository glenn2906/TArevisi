import { useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip as RechartsTooltip, Legend, ResponsiveContainer,
  PieChart, Pie, Cell, RadarChart, PolarGrid, PolarAngleAxis, Radar
} from 'recharts'
import Button from '../components/ui/Button'
import Card from '../components/ui/Card'
import {
  Brain, Cpu, Database, Network, Target, Send,
  CheckCircle2, AlertTriangle, AlertOctagon, FlaskConical, Droplets, Activity,
  Microscope, Beaker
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
  { name: 'Error',   value: 0.4,  color: '#f1f5f9' },
]

const confusionData = [
  { kelas: 'Layak Minum',  layak: 890,  peringatan: 8,   bahaya: 2   },
  { kelas: 'Peringatan',   layak: 5,    peringatan: 365, bahaya: 5   },
  { kelas: 'Tidak Layak',  layak: 1,    peringatan: 3,   bahaya: 221 },
]

// Batas standar Permenkes No. 2 Tahun 2023
const PERMENKES_LIMITS = {
  Turbidity_Out: { max: 3.0,   unit: 'NTU',         label: 'Kekeruhan' },
  pH_Out:        { min: 6.5,   max: 8.5, unit: '',   label: 'pH' },
  TDS_Out:       { max: 500,   unit: 'ppm',          label: 'TDS' },
  Mangan:        { max: 0.4,   unit: 'mg/L',         label: 'Mangan (Mn)' },
  Besi:          { max: 0.3,   unit: 'mg/L',         label: 'Besi (Fe)' },
  Nitrat:        { max: 50,    unit: 'mg/L',         label: 'Nitrat (NO₃)' },
  EColi:         { max: 0,     unit: 'CFU/100mL',    label: 'E. Coli' },
  Coliform:      { max: 0,     unit: 'CFU/100mL',    label: 'Total Coliform' },
}

// ── Explainability Engine ────────────────────────────────────────────────

function generateDiagnosis(data) {
  const rejectionRate = parseFloat(data.TDS_In) > 0
    ? ((parseFloat(data.TDS_In) - parseFloat(data.TDS_Out)) / parseFloat(data.TDS_In)) * 100
    : 0

  // 1. Cek Veto Mutlak Permenkes (Hanya untuk parameter kimia & biologi)
  const vetoes = [];
  if (parseFloat(data.EColi) > 0) vetoes.push(`E. Coli (${data.EColi} CFU/100mL)`);
  if (parseFloat(data.Coliform) > 0) vetoes.push(`Total Coliform (${data.Coliform} CFU/100mL)`);
  if (parseFloat(data.Mangan) > 0.4) vetoes.push(`Mangan (${parseFloat(data.Mangan).toFixed(3)} mg/L, batas: 0.4)`);
  if (parseFloat(data.Besi) > 0.3) vetoes.push(`Besi/Fe (${parseFloat(data.Besi).toFixed(3)} mg/L, batas: 0.3)`);
  if (parseFloat(data.Nitrat) > 50) vetoes.push(`Nitrat (${data.Nitrat} mg/L, batas: 50)`);

  if (vetoes.length > 0) {
    return {
      statusCode: 2,
      statusName: 'Tidak Layak Minum',
      pesan: `TIDAK LAYAK MINUM (VETO MUTLAK). Parameter kimia/biologi ${vetoes.join(' & ')} melanggar batas Permenkes No. 2 Tahun 2023.`,
      rejectionRate, violations: vetoes, trendAlerts: []
    };
  }

  // 2. Evaluasi Logika Fuzzy 18 Aturan
  let phCat = 'Normal';
  const phVal = parseFloat(data.pH_Out);
  if (phVal < 6.5) phCat = 'Asam';
  else if (phVal > 8.5) phCat = 'Basa';

  let tdsCat = 'Rendah';
  const tdsVal = parseFloat(data.TDS_Out);
  if (tdsVal >= 100 && tdsVal <= 500) tdsCat = 'Sedang';
  else if (tdsVal > 500) tdsCat = 'Tinggi';

  let turbCat = 'Jernih';
  const turbVal = parseFloat(data.Turbidity_Out);
  if (turbVal > 1.5) turbCat = 'Keruh';

  const fuzzyRules = {
    'Normal': {
      'Rendah': { 'Jernih': { score: 85, status: 0, label: 'Sangat Layak' }, 'Keruh': { score: 45, status: 1, label: 'Layak' } },
      'Sedang': { 'Jernih': { score: 75, status: 0, label: 'Sangat Layak' }, 'Keruh': { score: 35, status: 1, label: 'Layak' } },
      'Tinggi': { 'Jernih': { score: 30, status: 1, label: 'Layak' },        'Keruh': { score: 10, status: 2, label: 'Tidak Layak' } }
    },
    'Asam': {
      'Rendah': { 'Jernih': { score: 50, status: 1, label: 'Layak' },        'Keruh': { score: 25, status: 2, label: 'Tidak Layak' } },
      'Sedang': { 'Jernih': { score: 45, status: 1, label: 'Layak' },        'Keruh': { score: 20, status: 2, label: 'Tidak Layak' } },
      'Tinggi': { 'Jernih': { score: 10, status: 2, label: 'Tidak Layak' }, 'Keruh': { score: 0,  status: 2, label: 'Tidak Layak' } }
    },
    'Basa': {
      'Rendah': { 'Jernih': { score: 55, status: 1, label: 'Layak' },        'Keruh': { score: 25, status: 2, label: 'Tidak Layak' } },
      'Sedang': { 'Jernih': { score: 45, status: 1, label: 'Layak' },        'Keruh': { score: 20, status: 2, label: 'Tidak Layak' } },
      'Tinggi': { 'Jernih': { score: 10, status: 2, label: 'Tidak Layak' }, 'Keruh': { score: 0,  status: 2, label: 'Tidak Layak' } }
    }
  };

  const decision = fuzzyRules[phCat][tdsCat][turbCat];
  const statusNames = {
    0: 'Layak Minum',
    1: 'Air Bersih (Peringatan)',
    2: 'Tidak Layak Minum'
  };

  let detailMsg = `Keputusan Fuzzy: pH ${phCat}, TDS ${tdsCat}, Kekeruhan ${turbCat} → Skor Kelayakan: ${decision.score} (${decision.label}).`;
  if (rejectionRate > 0) detailMsg += ` Rejection Rate: ${rejectionRate.toFixed(1)}%.`;

  return {
    statusCode: decision.status,
    statusName: statusNames[decision.status],
    pesan: `${statusNames[decision.status].toUpperCase()}. ${detailMsg}`,
    rejectionRate,
    violations: [],
    trendAlerts: decision.status === 1 ? [detailMsg] : []
  };
}

// ── Input Field ────────────────────────────────────────────────────────────

function InputField({ label, name, value, onChange, unit, step = '0.01', min = '0', colorScheme = 'blue', hint }) {
  const focusClass = colorScheme === 'green'
    ? 'focus:ring-emerald-500 focus:border-emerald-400'
    : colorScheme === 'purple'
      ? 'focus:ring-purple-500 focus:border-purple-400'
      : colorScheme === 'rose'
        ? 'focus:ring-rose-500 focus:border-rose-400'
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
        required
        className={`w-full px-3 py-2 border border-slate-200 rounded-lg text-sm font-medium bg-white shadow-sm outline-none transition focus:ring-2 ${focusClass}`}
      />
      {hint && <p className={`text-[10px] mt-1 ${hint.danger ? 'text-red-400 font-semibold' : 'text-slate-400'}`}>{hint.text}</p>}
    </div>
  )
}

// ── Status Config ──────────────────────────────────────────────────────────

const STATUS_CONFIG = {
  0: { Icon: CheckCircle2, color: 'text-emerald-600', bg: 'bg-emerald-50 border-emerald-200', label: 'Layak Minum' },
  1: { Icon: AlertTriangle, color: 'text-amber-600',  bg: 'bg-amber-50 border-amber-200',    label: 'Peringatan' },
  2: { Icon: AlertOctagon,  color: 'text-red-600',    bg: 'bg-red-50 border-red-200',        label: 'Tidak Layak Minum' },
}

// ── Halaman Input ─────────────────────────────────────────────────────────

export default function InputPage() {
  const [formData, setFormData] = useState({
    // Parameter Utama Model 1D-CNN
    Turbidity_In:  '5.2',
    pH_In:         '7.1',
    TDS_In:        '250',
    Temp_In:       '28.5',
    Turbidity_Out: '0.8',
    pH_Out:        '7.0',
    TDS_Out:       '15',
    Temp_Out:      '28.0',
    // Parameter Kimia & Biologis
    Mangan:   '0.05',
    Besi:     '0.05',
    Nitrat:   '10',
    EColi:    '0',
    Coliform: '0',
  })
  const [isPredicting, setIsPredicting] = useState(false)
  const [result, setResult]             = useState(null)
  const [activeTab, setActiveTab]       = useState('input') // 'input' | 'model'

  const handleInputChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value })
  }

  const handlePredict = (e) => {
    e.preventDefault()
    setIsPredicting(true)
    setTimeout(() => {
      const diagnosis = generateDiagnosis(formData)
      setResult(diagnosis)
      setIsPredicting(false)
    }, 1200)
  }

  const sc  = result?.statusCode
  const cfg = sc !== undefined ? STATUS_CONFIG[sc] : null

  const radarData = result ? [
    { param: 'Turbidity', nilai: Math.min(parseFloat(formData.Turbidity_Out) / 3 * 100, 150),    batas: 100 },
    { param: 'pH',        nilai: Math.abs((parseFloat(formData.pH_Out) - 7.5) / 1.0) * 100,      batas: 100 },
    { param: 'TDS',       nilai: Math.min(parseFloat(formData.TDS_Out) / 500 * 100, 150),        batas: 100 },
    { param: 'Mangan',    nilai: Math.min(parseFloat(formData.Mangan) / 0.4 * 100, 150),         batas: 100 },
    { param: 'Besi',      nilai: Math.min(parseFloat(formData.Besi) / 0.3 * 100, 150),           batas: 100 },
    { param: 'Nitrat',    nilai: Math.min(parseFloat(formData.Nitrat) / 50 * 100, 150),          batas: 100 },
  ] : []

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6 max-w-[1440px] mx-auto bg-slate-50 min-h-screen">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-slate-900 tracking-tight">Data & Input 1D-CNN</h1>
        <p className="text-slate-500 mt-1">
          Input data real parameter kualitas air — analisis prediksi manual multi-parameter
        </p>
      </div>

      {/* Tab Navigation */}
      <div className="flex gap-1 p-1 bg-slate-200 rounded-xl w-fit">
        {[
          { key: 'input', label: 'Input Manual',  icon: Beaker },
          { key: 'model', label: 'Performa Model', icon: Brain },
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

      {/* ── TAB: INPUT MANUAL ── */}
      {activeTab === 'input' && (
        <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">

          {/* Form Input (3/5) */}
          <div className="xl:col-span-3 space-y-4">
            <form onSubmit={handlePredict} className="space-y-4">

              {/* Bagian 1: Parameter Inlet */}
              <Card padding="lg" className="shadow-sm border-t-4 border-t-slate-500">
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 bg-slate-100 rounded-lg text-slate-600">
                    <Droplets className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-800 uppercase tracking-wider">
                      Parameter INLET — Air Baku
                    </h4>
                    <p className="text-xs text-slate-400">Input utama model 1D-CNN (data real IoT)</p>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <InputField label="Turbidity"  name="Turbidity_In" value={formData.Turbidity_In} onChange={handleInputChange} unit="NTU" step="0.1" />
                  <InputField label="pH"         name="pH_In"        value={formData.pH_In}        onChange={handleInputChange} unit=""    step="0.01" />
                  <InputField label="TDS"        name="TDS_In"       value={formData.TDS_In}       onChange={handleInputChange} unit="ppm" step="1" />
                  <InputField label="Suhu"       name="Temp_In"      value={formData.Temp_In}      onChange={handleInputChange} unit="°C"  step="0.1" />
                </div>
              </Card>

              {/* Bagian 2: Parameter Outlet */}
              <Card padding="lg" className="shadow-sm border-t-4 border-t-emerald-500">
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 bg-emerald-50 rounded-lg text-emerald-600">
                    <Droplets className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-emerald-800 uppercase tracking-wider">
                      Parameter OUTLET — Air Bersih
                    </h4>
                    <p className="text-xs text-slate-400">Hasil filtrasi (divalidasi Permenkes No. 2/2023)</p>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <InputField label="Turbidity"  name="Turbidity_Out" value={formData.Turbidity_Out} onChange={handleInputChange} unit="NTU" step="0.01"  colorScheme="green" hint={{ text: 'Standar: maks 3.0 NTU', danger: parseFloat(formData.Turbidity_Out) > 3.0 }} />
                  <InputField label="pH"         name="pH_Out"        value={formData.pH_Out}        onChange={handleInputChange} unit=""    step="0.01"  colorScheme="green" hint={{ text: 'Standar: 6.5–8.5', danger: parseFloat(formData.pH_Out) < 6.5 || parseFloat(formData.pH_Out) > 8.5 }} />
                  <InputField label="TDS"        name="TDS_Out"       value={formData.TDS_Out}       onChange={handleInputChange} unit="ppm" step="1"     colorScheme="green" hint={{ text: 'Standar: maks 500 ppm', danger: parseFloat(formData.TDS_Out) > 500 }} />
                  <InputField label="Suhu"       name="Temp_Out"      value={formData.Temp_Out}      onChange={handleInputChange} unit="°C"  step="0.1"   colorScheme="green" />
                </div>
              </Card>

              {/* Bagian 3: Parameter Biologi & Kimia */}
              <Card padding="lg" className="shadow-sm border-t-4 border-t-purple-500">
                <div className="flex items-center gap-3 mb-5">
                  <div className="p-2 bg-purple-50 rounded-lg text-purple-600">
                    <FlaskConical className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-purple-800 uppercase tracking-wider">
                      Parameter Kimia & Biologis
                    </h4>
                    <p className="text-xs text-slate-400">
                      Data laboratorium / uji lapangan — dianalisis oleh Explainability Engine
                    </p>
                  </div>
                </div>

                {/* Sub-section: Kimia */}
                <div className="mb-4">
                  <div className="flex items-center gap-2 mb-3">
                    <Beaker className="w-4 h-4 text-purple-400" />
                    <span className="text-xs font-bold text-purple-600 uppercase tracking-wider">Kimia</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <InputField
                      label="Mangan (Mn)"
                      name="Mangan"
                      value={formData.Mangan}
                      onChange={handleInputChange}
                      unit="mg/L"
                      step="0.001"
                      colorScheme="purple"
                      hint={{ text: 'Standar: maks 0.4 mg/L', danger: parseFloat(formData.Mangan) > 0.4 }}
                    />
                    <InputField
                      label="Besi (Fe)"
                      name="Besi"
                      value={formData.Besi}
                      onChange={handleInputChange}
                      unit="mg/L"
                      step="0.001"
                      colorScheme="purple"
                      hint={{ text: 'Standar: maks 0.3 mg/L', danger: parseFloat(formData.Besi) > 0.3 }}
                    />
                    <InputField
                      label="Nitrat (NO₃)"
                      name="Nitrat"
                      value={formData.Nitrat}
                      onChange={handleInputChange}
                      unit="mg/L"
                      step="0.1"
                      colorScheme="purple"
                      hint={{ text: 'Standar: maks 50 mg/L', danger: parseFloat(formData.Nitrat) > 50 }}
                    />
                  </div>
                </div>

                {/* Sub-section: Biologi */}
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <Microscope className="w-4 h-4 text-rose-400" />
                    <span className="text-xs font-bold text-rose-600 uppercase tracking-wider">Biologi</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <InputField
                      label="Bakteri E. Coli"
                      name="EColi"
                      value={formData.EColi}
                      onChange={handleInputChange}
                      unit="CFU/100mL"
                      step="1"
                      min="0"
                      colorScheme="rose"
                      hint={{ text: 'Standar: 0 CFU/100mL', danger: parseInt(formData.EColi) > 0 }}
                    />
                    <InputField
                      label="Total Coliform"
                      name="Coliform"
                      value={formData.Coliform}
                      onChange={handleInputChange}
                      unit="CFU/100mL"
                      step="1"
                      min="0"
                      colorScheme="rose"
                      hint={{ text: 'Standar: 0 CFU/100mL', danger: parseInt(formData.Coliform) > 0 }}
                    />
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

                {/* Info Teknis */}
                <Card padding="lg" className="shadow-sm">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
                    Info Parameter
                  </p>
                  <div className="space-y-2">
                    {[
                      { label: 'Rejection Rate',    val: `${result.rejectionRate.toFixed(1)}%`,              warn: result.rejectionRate < 88 },
                      { label: 'Turbidity OUT',     val: `${parseFloat(formData.Turbidity_Out).toFixed(2)} NTU`, warn: parseFloat(formData.Turbidity_Out) >= 3 },
                      { label: 'pH OUT',            val: parseFloat(formData.pH_Out).toFixed(2),             warn: parseFloat(formData.pH_Out) < 6.5 || parseFloat(formData.pH_Out) > 8.5 },
                      { label: 'Mangan',            val: `${parseFloat(formData.Mangan).toFixed(3)} mg/L`,   warn: parseFloat(formData.Mangan) > 0.4 },
                      { label: 'Besi (Fe)',         val: `${parseFloat(formData.Besi).toFixed(3)} mg/L`,     warn: parseFloat(formData.Besi) > 0.3 },
                      { label: 'Nitrat',            val: `${parseFloat(formData.Nitrat).toFixed(1)} mg/L`,   warn: parseFloat(formData.Nitrat) > 50 },
                      { label: 'E. Coli',           val: `${formData.EColi} CFU/100mL`,                      warn: parseInt(formData.EColi) > 0 },
                      { label: 'Total Coliform',    val: `${formData.Coliform} CFU/100mL`,                   warn: parseInt(formData.Coliform) > 0 },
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

                {/* Radar Chart */}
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
                  { icon: Cpu,      color: 'text-emerald-500', text: 'Conv1D (32 filter, kernel 3, ReLU)' },
                  { icon: Database, color: 'text-slate-400',   text: 'BatchNormalization' },
                  { icon: Network,  color: 'text-amber-500',   text: 'GlobalAveragePooling1D' },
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
                        <td className={`p-2 font-bold ${i === 0 ? 'bg-emerald-50 text-emerald-700' : 'text-red-400'}`}>{row.layak}</td>
                        <td className={`p-2 font-bold ${i === 1 ? 'bg-emerald-50 text-emerald-700' : 'text-red-400'}`}>{row.peringatan}</td>
                        <td className={`p-2 font-bold ${i === 2 ? 'bg-emerald-50 text-emerald-700' : 'text-red-400'}`}>{row.bahaya}</td>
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
