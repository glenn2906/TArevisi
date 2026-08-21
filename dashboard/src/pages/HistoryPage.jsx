import { useState, useEffect, useCallback, useMemo } from 'react'
import { format, subDays, startOfDay, endOfDay } from 'date-fns'
import { id } from 'date-fns/locale'
import Button from '../components/ui/Button'
import Card from '../components/ui/Card'
import {
  Calendar, Download, Filter, Radio, WifiOff,
  CheckCircle2, AlertTriangle, AlertOctagon,
  ChevronDown, ChevronUp, BarChart3, Trash2, FileSpreadsheet,
  RotateCcw, Send, Check, AlertCircle, Loader2, Sparkles
} from 'lucide-react'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const WS_URL = import.meta.env.VITE_WS_URL ? `${import.meta.env.VITE_WS_URL}/ws/sensor` : 'ws://localhost:8000/ws/sensor'
const MAX_HISTORY = 1000  // maks baris yang disimpan di memori

// ── Status config ─────────────────────────────────────────────────────────
const KELAS_MAP = {
  0: { label: 'Layak Minum', cls: 'bg-emerald-100 text-emerald-700 border-emerald-200', Icon: CheckCircle2 },
  1: { label: 'Peringatan', cls: 'bg-amber-100 text-amber-700 border-amber-200', Icon: AlertTriangle },
  2: { label: 'Tidak Layak Minum', cls: 'bg-red-100 text-red-700 border-red-200', Icon: AlertOctagon },
}

// ── Klasifikasi rule-based (mirror dari Dashboard) ────────────────────────
const LIMITS = {
  TURBIDITY_MAX: 3.0,
  PH_MIN: 6.5, PH_MAX: 8.5,
  MANGAN_MAX: 0.4, BESI_MAX: 0.3, NITRAT_MAX: 50,
}

// Matriks Keputusan Fuzzy 18 Aturan (Permutasi Penuh)
const FUZZY_RULES = {
  'Normal': {
    'Rendah': { 'Jernih': { score: 85, status: 0, label: 'Sangat Layak' }, 'Keruh': { score: 45, status: 1, label: 'Layak' } },
    'Sedang': { 'Jernih': { score: 75, status: 0, label: 'Sangat Layak' }, 'Keruh': { score: 35, status: 1, label: 'Layak' } },
    'Tinggi': { 'Jernih': { score: 30, status: 1, label: 'Layak' }, 'Keruh': { score: 10, status: 2, label: 'Tidak Layak' } }
  },
  'Asam': {
    'Rendah': { 'Jernih': { score: 50, status: 1, label: 'Layak' }, 'Keruh': { score: 25, status: 2, label: 'Tidak Layak' } },
    'Sedang': { 'Jernih': { score: 45, status: 1, label: 'Layak' }, 'Keruh': { score: 20, status: 2, label: 'Tidak Layak' } },
    'Tinggi': { 'Jernih': { score: 10, status: 2, label: 'Tidak Layak' }, 'Keruh': { score: 0, status: 2, label: 'Tidak Layak' } }
  },
  'Basa': {
    'Rendah': { 'Jernih': { score: 55, status: 1, label: 'Layak' }, 'Keruh': { score: 25, status: 2, label: 'Tidak Layak' } },
    'Sedang': { 'Jernih': { score: 45, status: 1, label: 'Layak' }, 'Keruh': { score: 20, status: 2, label: 'Tidak Layak' } },
    'Tinggi': { 'Jernih': { score: 10, status: 2, label: 'Tidak Layak' }, 'Keruh': { score: 0, status: 2, label: 'Tidak Layak' } }
  }
};

function getFuzzyDecision(d) {
  let phCat = 'Normal';
  if (d.pH_Out < 6.5) phCat = 'Asam';
  else if (d.pH_Out > 8.5) phCat = 'Basa';

  let tdsCat = 'Rendah';
  if (d.TDS_Out >= 100 && d.TDS_Out <= 500) tdsCat = 'Sedang';
  else if (d.TDS_Out > 500) tdsCat = 'Tinggi';

  let turbCat = 'Jernih';
  if (d.Turbidity_Out > 1.5) turbCat = 'Keruh';

  return { phCat, tdsCat, turbCat, ...FUZZY_RULES[phCat][tdsCat][turbCat] };
}

function classifyData(d) {
  if (
    d.EColi > 0 || d.Coliform > 0 ||
    d.Mangan > LIMITS.MANGAN_MAX ||
    d.Besi > LIMITS.BESI_MAX ||
    d.Nitrat > LIMITS.NITRAT_MAX
  ) return 2;

  return getFuzzyDecision(d).status;
}

function diagnose(d, code) {
  const v = [];
  if (d.EColi > 0) v.push(`E.Coli ${d.EColi} CFU/100mL`);
  if (d.Coliform > 0) v.push(`Coliform ${d.Coliform} CFU/100mL`);
  if (d.Mangan > LIMITS.MANGAN_MAX) v.push(`Mangan ${d.Mangan} mg/L`);
  if (d.Besi > LIMITS.BESI_MAX) v.push(`Besi ${d.Besi} mg/L`);
  if (d.Nitrat > LIMITS.NITRAT_MAX) v.push(`Nitrat ${d.Nitrat} mg/L`);

  if (v.length > 0) {
    return `TIDAK LAYAK MINUM (VETO MUTLAK). Parameter kimia/biologi ${v.join(', ')} melanggar batas Permenkes No. 2 Tahun 2023.`;
  }

  const decision = getFuzzyDecision(d);
  const statusNames = {
    0: 'LAYAK MINUM',
    1: 'PERINGATAN',
    2: 'TIDAK LAYAK MINUM'
  };

  return `${statusNames[code]}. Keputusan Fuzzy: pH ${decision.phCat}, TDS ${decision.tdsCat}, Kekeruhan ${decision.turbCat} → Skor Kelayakan: ${decision.score} (${decision.label}).`;
}

// ── Status Badge ──────────────────────────────────────────────────────────
function StatusBadge({ code }) {
  const cfg = KELAS_MAP[code]
  if (!cfg) return null
  const { Icon } = cfg
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${cfg.cls}`}>
      <Icon className="w-3.5 h-3.5" />
      {cfg.label}
    </span>
  )
}

// ── Ekspor CSV ────────────────────────────────────────────────────────────
function exportToCSV(data, dateRangeInfo = '') {
  const headers = [
    'No', 'Waktu', 'Sumber',
    'Turbidity OUT (NTU)', 'pH OUT', 'TDS OUT (ppm)', 'Suhu OUT (°C)',
    'Status', 'Diagnosa'
  ]
  const rows = data.map(r => [
    r.id,
    format(r.timestamp, 'dd/MM/yyyy HH:mm:ss'),
    r.source,
    r.turbidity_out,
    r.ph_out,
    r.tds_out,
    r.temp_out,
    r.status_label,
    `"${(r.diagnosis || '').replace(/"/g, '""')}"`,
  ])
  const headerInfo = dateRangeInfo ? `# Rentang Filter: ${dateRangeInfo}\n` : ''
  const csv = [headerInfo + headers.join(','), ...rows.map(r => r.join(','))].join('\n')
  const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = `histori_sensor_${format(new Date(), 'yyyyMMdd_HHmm')}.csv`
  a.click(); URL.revokeObjectURL(url)
}

// ── Ekspor Excel ──────────────────────────────────────────────────────────
async function exportToExcel(data, dateRangeInfo = '') {
  if (!window.XLSX) {
    await new Promise((resolve, reject) => {
      const s = document.createElement('script')
      s.src = 'https://cdn.sheetjs.com/xlsx-latest/package/dist/xlsx.full.min.js'
      s.onload = resolve; s.onerror = reject
      document.head.appendChild(s)
    })
  }
  const XLSX = window.XLSX
  const wsData = [
    ['LAPORAN HISTORI SENSOR KUALITAS AIR MINUM'],
    [`Diekspor: ${format(new Date(), 'dd MMMM yyyy, HH:mm', { locale: id })}`],
    [dateRangeInfo ? `Rentang Tanggal: ${dateRangeInfo}` : 'Rentang Tanggal: Semua Data'],
    ['Referensi: Permenkes No. 2 Tahun 2023'],
    [],
    ['No', 'Waktu', 'Sumber', 'Turbidity OUT (NTU)', 'pH OUT', 'TDS OUT (ppm)', 'Suhu OUT (°C)', 'Status', 'Diagnosa'],
    ...data.map(r => [
      r.id,
      format(r.timestamp, 'dd/MM/yyyy HH:mm:ss'),
      r.source,
      parseFloat(r.turbidity_out || 0),
      parseFloat(r.ph_out || 0),
      parseFloat(r.tds_out || 0),
      parseFloat(r.temp_out || 0),
      r.status_label,
      r.diagnosis,
    ])
  ]
  const ws = XLSX.utils.aoa_to_sheet(wsData)
  ws['!cols'] = [{ wch: 5 }, { wch: 22 }, { wch: 10 }, { wch: 18 }, { wch: 8 }, { wch: 14 }, { wch: 12 }, { wch: 24 }, { wch: 60 }]
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'Histori Sensor')

  // Sheet ringkasan
  const layak = data.filter(d => d.status_code === 0).length
  const pering = data.filter(d => d.status_code === 1).length
  const bahaya = data.filter(d => d.status_code === 2).length
  const wsSumm = XLSX.utils.aoa_to_sheet([
    ['RINGKASAN STATISTIK'], [],
    ['Total Data', data.length],
    ['Layak Minum', layak, `${data.length ? (layak / data.length * 100).toFixed(1) : 0}%`],
    ['Peringatan', pering, `${data.length ? (pering / data.length * 100).toFixed(1) : 0}%`],
    ['Tidak Layak', bahaya, `${data.length ? (bahaya / data.length * 100).toFixed(1) : 0}%`],
    [],
    ['Rata-rata Turbidity OUT (NTU)', data.length ? (data.reduce((s, d) => s + parseFloat(d.turbidity_out || 0), 0) / data.length).toFixed(2) : 0],
    ['Rata-rata pH OUT', data.length ? (data.reduce((s, d) => s + parseFloat(d.ph_out || 0), 0) / data.length).toFixed(2) : 0],
    ['Rata-rata Suhu OUT (°C)', data.length ? (data.reduce((s, d) => s + parseFloat(d.temp_out || 0), 0) / data.length).toFixed(1) : 0],
  ])
  XLSX.utils.book_append_sheet(wb, wsSumm, 'Ringkasan')
  XLSX.writeFile(wb, `histori_sensor_${format(new Date(), 'yyyyMMdd_HHmm')}.xlsx`)
}

// ── Komponen Utama ────────────────────────────────────────────────────────
export default function HistoriSensorPage() {
  const [history, setHistory] = useState([])
  const [filterStatus, setFilter] = useState('Semua')
  const [selectedNode, setSelectedNode] = useState('all') // 'all' | 'node1' | 'node2'
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [activeDatePreset, setActiveDatePreset] = useState('all')
  const [isLoading, setIsLoading] = useState(false)
  const [wsStatus, setWsStatus] = useState('disconnected')
  const [showDiag, setShowDiag] = useState(null)
  const [page, setPage] = useState(1)
  const [isExporting, setIsExporting] = useState(false)

  // WhatsApp test trigger state
  const [isTestingWA, setIsTestingWA] = useState(false)
  const [waTestResult, setWaTestResult] = useState(null)
  const counterRef = { current: 0 }

  const ITEMS_PER_PAGE = 15

  // ── Load Histori dari Backend Database MySQL dengan Filter ───────────────
  const fetchHistoryFromDB = useCallback(async (node, start, end) => {
    setIsLoading(true)
    try {
      let url = `${API_BASE_URL}/api/history?node_id=${node}&limit=500`
      if (start) url += `&start_date=${encodeURIComponent(start)}`
      if (end) url += `&end_date=${encodeURIComponent(end)}`

      const res = await fetch(url)
      const resData = await res.json()

      if (resData && Array.isArray(resData.data)) {
        if (resData.node_filter === 'node1' || resData.node_filter === 'node2') {
          const loaded = resData.data.map(r => ({
            id: r.id,
            node_id: r.node_id,
            node_name: r.node_name || (r.node_id === 'node1' ? 'Node Sensor 1 (Inlet)' : 'Node Sensor 2 (Outlet)'),
            timestamp: new Date(r.created_at || Date.now()),
            source: 'MQTT Real',
            turbidity: parseFloat(r.turbidity || 0).toFixed(2),
            ph: parseFloat(r.ph || 7.0).toFixed(2),
            tds: parseFloat(r.tds || 0).toFixed(1),
            temp: parseFloat(r.temp || 25.0).toFixed(1),
            status_code: 0,
            status_label: r.node_id === 'node1' ? 'Node 1 (Air Baku)' : 'Node 2 (Air Bersih)',
            diagnosis: `Telemetry ${r.node_name || r.node_id}: Turbidity ${r.turbidity} NTU, pH ${r.ph}, TDS ${r.tds} ppm, Temp ${r.temp}°C`,
            raw: r,
          }))
          setHistory(loaded)
        } else {
          const loaded = resData.data.map(r => {
            const code = r.status_code ?? 0
            const cfg = KELAS_MAP[code] || KELAS_MAP[0]
            return {
              id: r.id,
              node_id: 'all',
              timestamp: new Date(r.created_at || Date.now()),
              source: r.source === 'manual' ? 'Input Manual' : 'MQTT Real',
              turbidity_out: parseFloat(r.turbidity_out || 0).toFixed(2),
              ph_out: parseFloat(r.ph_out || 7.0).toFixed(2),
              tds_out: parseFloat(r.tds_out || 0).toFixed(1),
              temp_out: parseFloat(r.temp_out || 25.0).toFixed(1),
              status_code: code,
              status_label: r.status_name || cfg.label,
              diagnosis: r.pesan_diagnosa || r.diagnosis || diagnose({
                Turbidity_Out: r.turbidity_out, pH_Out: r.ph_out, TDS_Out: r.tds_out,
                EColi: r.ecoli, Coliform: r.coliform, Mangan: r.mangan, Besi: r.besi, Nitrat: r.nitrat
              }, code),
              raw: r,
            }
          })
          setHistory(loaded)
        }
      } else {
        setHistory([])
      }
    } catch (err) {
      console.error('Gagal memuat histori DB:', err)
    } finally {
      setIsLoading(false)
    }
  }, [])

  // Efek untuk fetch data saat node filter atau date range berubah
  useEffect(() => {
    fetchHistoryFromDB(selectedNode, startDate, endDate)
  }, [selectedNode, startDate, endDate, fetchHistoryFromDB])

  // ── Handler Presets Rentang Tanggal ──────────────────────────────────────
  const handlePresetDate = (preset) => {
    setActiveDatePreset(preset)
    setPage(1)
    const todayStr = format(new Date(), 'yyyy-MM-dd')

    if (preset === 'today') {
      setStartDate(todayStr)
      setEndDate(todayStr)
    } else if (preset === '7d') {
      setStartDate(format(subDays(new Date(), 7), 'yyyy-MM-dd'))
      setEndDate(todayStr)
    } else if (preset === '30d') {
      setStartDate(format(subDays(new Date(), 30), 'yyyy-MM-dd'))
      setEndDate(todayStr)
    } else {
      setStartDate('')
      setEndDate('')
    }
  }

  const handleResetDate = () => {
    setActiveDatePreset('all')
    setStartDate('')
    setEndDate('')
    setPage(1)
  }

  // ── Uji Kirim WhatsApp Alert ─────────────────────────────────────────────
  const handleTestWhatsApp = async (statusCode = 2) => {
    setIsTestingWA(true)
    setWaTestResult(null)
    try {
      const res = await fetch(`${API_BASE_URL}/api/whatsapp/test?status_code=${statusCode}`, {
        method: 'POST'
      })
      const data = await res.json()
      setWaTestResult(data)
      setTimeout(() => setWaTestResult(null), 7000)
    } catch (err) {
      setWaTestResult({ success: false, message: `Koneksi gagal: ${err.message}` })
      setTimeout(() => setWaTestResult(null), 7000)
    } finally {
      setIsTestingWA(false)
    }
  }

  // ── WebSocket: terima data real-time ─────────────────────────────────────
  const addEntry = useCallback((raw) => {
    try {
      const d = JSON.parse(raw)
      if (d.type === 'connection') return

      const code = classifyData(d)
      const cfg = KELAS_MAP[code]
      counterRef.current += 1

      const entry = {
        id: counterRef.current,
        timestamp: new Date(),
        source: d._sim ? 'Simulasi' : 'MQTT Real',
        turbidity_out: parseFloat(d.Turbidity_Out || 0).toFixed(2),
        ph_out: parseFloat(d.pH_Out || 7.0).toFixed(2),
        tds_out: parseFloat(d.TDS_Out || 0).toFixed(1),
        temp_out: parseFloat(d.Temp_Out || 25.0).toFixed(1),
        status_code: code,
        status_label: cfg.label,
        diagnosis: diagnose(d, code),
        raw: d,
      }

      setHistory(prev => {
        // Jika filter tanggal sedang aktif dan tanggal entry tidak match, jangan tambah
        const next = [entry, ...prev]
        return next.length > MAX_HISTORY ? next.slice(0, MAX_HISTORY) : next
      })
    } catch (e) { console.error('Parse error:', e) }
  }, [])

  useEffect(() => {
    let ws
    let ping

    function connect() {
      setWsStatus('connecting')
      ws = new WebSocket(WS_URL)

      ws.onopen = () => {
        setWsStatus('connected')
        ping = setInterval(() => ws.readyState === WebSocket.OPEN && ws.send('ping'), 20000)
      }
      ws.onmessage = (e) => addEntry(e.data)
      ws.onclose = () => {
        setWsStatus('disconnected')
        clearInterval(ping)
        setTimeout(connect, 3000)
      }
      ws.onerror = () => setWsStatus('disconnected')
    }

    connect()
    return () => { clearInterval(ping); ws?.close() }
  }, [addEntry])

  // ── BroadcastChannel: terima data simulasi lokal ─────────────────────────
  useEffect(() => {
    const simChannel = new BroadcastChannel('aquaguard_sim')
    simChannel.onmessage = (e) => {
      addEntry(JSON.stringify(e.data))
    }
    return () => simChannel.close()
  }, [addEntry])

  // ── Filter Status & Pagination ───────────────────────────────────────────
  const filtered = useMemo(() => {
    return filterStatus === 'Semua'
      ? history
      : history.filter(h => h.status_label === filterStatus)
  }, [history, filterStatus])

  const totalPages = Math.ceil(filtered.length / ITEMS_PER_PAGE) || 1
  const pageData = filtered.slice((page - 1) * ITEMS_PER_PAGE, page * ITEMS_PER_PAGE)

  const handleFilter = (val) => { setFilter(val); setPage(1) }
  const handleClear = () => { setHistory([]); setPage(1) }

  const stats = useMemo(() => ({
    total: history.length,
    layak: history.filter(h => h.status_code === 0).length,
    peringatan: history.filter(h => h.status_code === 1).length,
    bahaya: history.filter(h => h.status_code === 2).length,
  }), [history])

  const wsColor = wsStatus === 'connected' ? 'text-emerald-600' : wsStatus === 'connecting' ? 'text-amber-500' : 'text-red-500'
  const wsLabel = wsStatus === 'connected' ? 'Menerima Data' : wsStatus === 'connecting' ? 'Menghubungkan...' : 'Terputus'

  const dateRangeLabel = startDate && endDate
    ? `${format(new Date(startDate), 'dd MMM yyyy', { locale: id })} - ${format(new Date(endDate), 'dd MMM yyyy', { locale: id })}`
    : startDate
      ? `Sejak ${format(new Date(startDate), 'dd MMM yyyy', { locale: id })}`
      : endDate
        ? `Hingga ${format(new Date(endDate), 'dd MMM yyyy', { locale: id })}`
        : 'Semua Waktu'

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6 max-w-[1440px] mx-auto bg-slate-50 min-h-screen">

      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-bold text-slate-900 tracking-tight">
              Histori Sensor & Telemetri
            </h1>
            <span className="hidden sm:inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-blue-800 border border-blue-200">
              <Sparkles className="w-3 h-3 text-blue-600" />Alert Active
            </span>
          </div>
          <p className="text-slate-500 mt-1">
            Rekaman historis dan real-time kualitas air IoT (Node 1 & 2) dengan filter rentang tanggal.
          </p>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          {/* WS status */}
          <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-sm font-medium shadow-sm ${wsColor}`}>
            {wsStatus === 'connected'
              ? <><Radio className="w-4 h-4" /><span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" /></>
              : <WifiOff className="w-4 h-4" />
            }
            {wsLabel}
          </div>

          {/* Test WhatsApp Button */}
          <button
            onClick={() => handleTestWhatsApp(2)}
            disabled={isTestingWA}
            className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-medium text-xs sm:text-sm shadow-sm transition-all disabled:opacity-50"
            title="Kirim pesan simulasi alert ke Admin"
          >
            {isTestingWA ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            <span>Uji Notif Message</span>
          </button>

          <Button variant="primary" className="shadow-md" onClick={() => exportToCSV(filtered, dateRangeLabel)}>
            <Download className="w-4 h-4 mr-2" /> CSV ({filtered.length})
          </Button>
          <Button variant="outline" className="bg-white shadow-sm" disabled={isExporting}
            onClick={async () => { setIsExporting(true); try { await exportToExcel(filtered, dateRangeLabel) } finally { setIsExporting(false) } }}>
            <FileSpreadsheet className="w-4 h-4 mr-2" />
            {isExporting ? 'Memproses...' : 'Excel'}
          </Button>
          <Button variant="secondary" className="shadow-sm" onClick={handleClear}>
            <Trash2 className="w-4 h-4 mr-2" /> Hapus
          </Button>
        </div>
      </div>

      {/* WhatsApp Test Feedback Alert */}
      {waTestResult && (
        <div className={`p-4 rounded-xl border flex items-start justify-between gap-3 animate-fadeIn ${waTestResult.success ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-red-50 border-red-200 text-red-900'
          }`}>
          <div className="flex items-center gap-2.5">
            {waTestResult.success ? <Check className="w-5 h-5 text-emerald-600 flex-shrink-0" /> : <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0" />}
            <div>
              <p className="text-sm font-bold">{waTestResult.success ? 'Notifikasi Message Berhasil Terkirim!' : 'Gagal Mengirim Notif'}</p>
              <p className="text-xs opacity-90">{waTestResult.message}</p>
            </div>
          </div>
          <button onClick={() => setWaTestResult(null)} className="text-xs font-semibold opacity-60 hover:opacity-100">✕</button>
        </div>
      )}

      {/* Statistik Bar */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Total Data Terfilter', val: stats.total, Icon: BarChart3, cls: 'border-blue-500 bg-blue-50/60 text-blue-700' },
          { label: 'Layak Minum', val: stats.layak, Icon: CheckCircle2, cls: 'border-emerald-500 bg-emerald-50/60 text-emerald-700' },
          { label: 'Peringatan', val: stats.peringatan, Icon: AlertTriangle, cls: 'border-amber-500 bg-amber-50/60 text-amber-700' },
          { label: 'Tidak Layak Minum', val: stats.bahaya, Icon: AlertOctagon, cls: 'border-red-500 bg-red-50/60 text-red-700' },
        ].map(({ label, val, Icon, cls }, i) => (
          <Card key={i} padding="md" className={`border-l-4 shadow-sm flex items-center gap-3 ${cls}`}>
            <div className="p-2.5 rounded-full bg-white/60"><Icon className="w-5 h-5" /></div>
            <div>
              <p className="text-xs font-semibold uppercase opacity-70">{label}</p>
              <p className="text-2xl font-bold">{val}</p>
            </div>
          </Card>
        ))}
      </div>

      {/* Filter Tanggal & Node Sensor Panel */}
      <Card className="p-4 md:p-5 shadow-sm bg-white border-slate-200">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">

          {/* Bagian Kiri: Presets & Date Inputs */}
          <div className="flex flex-col sm:flex-row sm:items-center gap-3 flex-wrap">
            <div className="flex items-center gap-2 text-slate-700 font-semibold text-sm">
              <Calendar className="w-4 h-4 text-blue-600" />
              <span>Rentang Tanggal:</span>
            </div>

            {/* Presets Cepat */}
            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg">
              {[
                { id: 'all', label: 'Semua' },
                { id: 'today', label: 'Hari Ini' },
                { id: '7d', label: '7 Hari' },
                { id: '30d', label: '30 Hari' }
              ].map(preset => (
                <button
                  key={preset.id}
                  onClick={() => handlePresetDate(preset.id)}
                  className={`px-3 py-1 rounded-md text-xs font-bold transition-all ${activeDatePreset === preset.id
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/60'
                    }`}
                >
                  {preset.label}
                </button>
              ))}
            </div>

            {/* Input Custom Date */}
            <div className="flex items-center gap-2">
              <input
                type="date"
                value={startDate}
                onChange={(e) => {
                  setStartDate(e.target.value)
                  setActiveDatePreset('custom')
                  setPage(1)
                }}
                className="px-2.5 py-1 text-xs border border-slate-200 rounded-lg text-slate-700 bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="Dari Tanggal"
              />
              <span className="text-slate-400 text-xs font-bold">s/d</span>
              <input
                type="date"
                value={endDate}
                onChange={(e) => {
                  setEndDate(e.target.value)
                  setActiveDatePreset('custom')
                  setPage(1)
                }}
                className="px-2.5 py-1 text-xs border border-slate-200 rounded-lg text-slate-700 bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="Sampai Tanggal"
              />

              {(startDate || endDate) && (
                <button
                  onClick={handleResetDate}
                  className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-100 text-slate-500 hover:text-slate-800 transition-all"
                  title="Reset Filter Tanggal"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Status Rentang yang Aktif */}
          <div className="flex items-center gap-2 text-xs text-slate-500 bg-slate-50 px-3 py-1.5 rounded-lg border border-slate-200 self-start lg:self-center">
            <span className="w-2 h-2 rounded-full bg-blue-500"></span>
            <span>Rentang Aktif: <strong className="text-slate-800">{dateRangeLabel}</strong></span>
          </div>

        </div>
      </Card>

      {/* Tabel Utama */}
      <Card className="flex flex-col shadow-sm overflow-hidden bg-white">

        {/* Toolbar Node & Status */}
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4 bg-slate-50/50">
          <div className="flex items-center gap-3 flex-wrap">

            {/* Pilihan Filter Node Sensor */}
            <div className="flex items-center gap-2 border-r border-slate-200 pr-3 mr-1">
              <span className="text-xs font-bold text-slate-500 uppercase">Filter Node:</span>
              <div className="flex gap-1 bg-slate-200/70 p-1 rounded-lg">
                <button
                  onClick={() => { setSelectedNode('all'); setPage(1) }}
                  className={`px-2.5 py-1 rounded-md text-xs font-bold transition-all ${selectedNode === 'all' ? 'bg-white text-blue-600 shadow' : 'text-slate-600 hover:text-slate-900'
                    }`}
                >
                  🌐 Semua Node
                </button>
                <button
                  onClick={() => { setSelectedNode('node1'); setPage(1) }}
                  className={`px-2.5 py-1 rounded-md text-xs font-bold transition-all ${selectedNode === 'node1' ? 'bg-white text-blue-600 shadow' : 'text-slate-600 hover:text-slate-900'
                    }`}
                >
                  💧 Node 1 (Inlet)
                </button>
                <button
                  onClick={() => { setSelectedNode('node2'); setPage(1) }}
                  className={`px-2.5 py-1 rounded-md text-xs font-bold transition-all ${selectedNode === 'node2' ? 'bg-white text-blue-600 shadow' : 'text-slate-600 hover:text-slate-900'
                    }`}
                >
                  🚰 Node 2 (Outlet)
                </button>
              </div>
            </div>

            {/* Filter Status (Hanya untuk Semua Node) */}
            {selectedNode === 'all' && (
              <div className="flex items-center gap-2">
                <Filter className="w-4 h-4 text-slate-400" />
                <span className="text-xs font-medium text-slate-600">Status:</span>
                <div className="flex gap-1.5 flex-wrap">
                  {['Semua', 'Layak Minum', 'Peringatan', 'Tidak Layak Minum'].map(opt => (
                    <button key={opt} onClick={() => handleFilter(opt)}
                      className={`px-2.5 py-1 rounded-full text-xs font-semibold transition-all ${filterStatus === opt
                        ? 'bg-blue-600 text-white shadow'
                        : 'bg-white border border-slate-200 text-slate-600 hover:border-blue-400 hover:text-blue-600'
                        }`}>
                      {opt}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2 text-sm text-slate-500">
            {isLoading && <Loader2 className="w-4 h-4 animate-spin text-blue-600" />}
            <span className="font-semibold text-slate-700">{filtered.length}</span> baris data
          </div>
        </div>

        {/* Loading State */}
        {isLoading && history.length === 0 && (
          <div className="flex flex-col items-center justify-center py-20 text-slate-400 gap-3">
            <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
            <p className="text-sm font-medium">Memuat histori data sensor dari database...</p>
          </div>
        )}

        {/* Empty state */}
        {!isLoading && history.length === 0 && (
          <div className="flex flex-col items-center justify-center py-20 text-slate-400 gap-4">
            <Calendar className="w-10 h-10 text-slate-300" />
            <div className="text-center">
              <p className="text-sm font-bold text-slate-700">
                Tidak ada data pada rentang tanggal & filter ini
              </p>
              <p className="text-xs text-slate-400 mt-1">
                Coba pilih rentang tanggal yang lebih luas atau klik "Reset Filter".
              </p>
            </div>
            <Button variant="secondary" onClick={handleResetDate} className="text-xs">
              <RotateCcw className="w-3.5 h-3.5 mr-1.5" /> Tampilkan Semua Waktu
            </Button>
          </div>
        )}

        {/* Table */}
        {history.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-white border-b border-slate-200 text-xs text-slate-500 uppercase tracking-wider">
                  <th className="p-3 font-bold w-8">#</th>
                  <th className="p-3 font-bold whitespace-nowrap">Waktu</th>
                  <th className="p-3 font-bold whitespace-nowrap text-center">Node / Sumber</th>
                  <th className="p-3 font-bold whitespace-nowrap text-right">{selectedNode === 'node1' ? 'Turbidity IN' : 'Turbidity OUT'}</th>
                  <th className="p-3 font-bold whitespace-nowrap text-right">{selectedNode === 'node1' ? 'pH IN' : 'pH OUT'}</th>
                  <th className="p-3 font-bold whitespace-nowrap text-right">{selectedNode === 'node1' ? 'TDS IN' : 'TDS OUT'}</th>
                  <th className="p-3 font-bold whitespace-nowrap text-right">{selectedNode === 'node1' ? 'Suhu IN' : 'Suhu OUT'}</th>
                  <th className="p-3 font-bold">{selectedNode === 'all' ? 'Status Prediksi' : 'Lokasi Sensor'}</th>
                  <th className="p-3 font-bold w-10 text-center">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {pageData.map((row) => (
                  <tr key={row.id} className="group">
                    <td colSpan={9} className="p-0">
                      <div
                        className={`grid grid-cols-[32px_1fr_100px_100px_80px_90px_90px_160px_40px] items-center hover:bg-slate-50 transition-colors cursor-pointer ${selectedNode === 'all' && row.status_code === 2
                          ? 'bg-red-50/80 hover:bg-red-100/90 text-red-950 font-medium'
                          : selectedNode === 'all' && row.status_code === 1
                            ? 'bg-amber-50/70 hover:bg-amber-100/80 text-amber-950'
                            : ''
                          }`}
                        onClick={() => setShowDiag(showDiag === row.id ? null : row.id)}
                      >
                        <div className={`p-3 font-mono text-xs ${row.status_code === 2 ? 'text-red-800' : 'text-slate-400'}`}>{row.id}</div>
                        <div className={`p-3 whitespace-nowrap font-medium text-xs ${row.status_code === 2 ? 'text-red-900 font-bold' : 'text-slate-700'}`}>
                          {format(row.timestamp, 'dd MMM yyyy, HH:mm:ss', { locale: id })}
                        </div>
                        <div className="p-3 text-center">
                          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${selectedNode === 'node1'
                            ? 'bg-blue-100 text-blue-700 border border-blue-200'
                            : selectedNode === 'node2'
                              ? 'bg-emerald-100 text-emerald-700 border border-emerald-200'
                              : row.source === 'MQTT Real'
                                ? 'bg-blue-100 text-blue-700'
                                : 'bg-amber-100 text-amber-700'
                            }`}>
                            {selectedNode === 'node1' ? '💧 Node 1' : selectedNode === 'node2' ? '🚰 Node 2' : (row.source === 'MQTT Real' ? '📡 Real' : '⚗ Sim')}
                          </span>
                        </div>
                        <div className={`p-3 font-mono text-xs text-right font-bold ${selectedNode === 'all' && row.status_code === 2 ? 'text-red-800' : 'text-slate-700'
                          }`}>
                          {selectedNode === 'all' ? row.turbidity_out : row.turbidity} <span className="font-normal text-slate-400">NTU</span>
                        </div>
                        <div className={`p-3 font-mono text-xs text-right font-bold ${selectedNode === 'all' && row.status_code === 2 ? 'text-red-800' : 'text-slate-700'
                          }`}>
                          {selectedNode === 'all' ? row.ph_out : row.ph}
                        </div>
                        <div className={`p-3 font-mono text-xs text-right ${selectedNode === 'all' && row.status_code === 2 ? 'text-red-800' : 'text-slate-700'}`}>
                          {selectedNode === 'all' ? row.tds_out : row.tds} <span className="text-slate-400">ppm</span>
                        </div>
                        <div className={`p-3 font-mono text-xs text-right ${selectedNode === 'all' && row.status_code === 2 ? 'text-red-800' : 'text-slate-700'}`}>
                          {selectedNode === 'all' ? row.temp_out : row.temp} <span className="text-slate-400">°C</span>
                        </div>
                        <div className="p-3">
                          {selectedNode === 'all' ? (
                            <StatusBadge code={row.status_code} />
                          ) : (
                            <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                              {row.node_id === 'node1' ? '📍 Pre-Filtrasi (Inlet)' : '📍 Post-Filtrasi (Outlet)'}
                            </span>
                          )}
                        </div>
                        <div className="p-3 text-center text-slate-400">
                          {showDiag === row.id ? <ChevronUp className="w-4 h-4 mx-auto" /> : <ChevronDown className="w-4 h-4 mx-auto" />}
                        </div>
                      </div>

                      {/* Expandable Diagnosa Row */}
                      {showDiag === row.id && (
                        <div className="bg-slate-900 p-4 border-t border-slate-800 text-left">
                          <p className="text-xs text-blue-300 font-bold uppercase tracking-wider mb-1">
                            📋 Diagnosa & Analisis Mutlak Permenkes No. 2 Tahun 2023
                          </p>
                          <p className="text-sm text-slate-200 leading-relaxed font-sans">{row.diagnosis}</p>
                          <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-400 font-mono bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
                            <span>Mangan (Mn): <strong className="text-slate-200">{row.raw?.Mangan ?? row.raw?.mangan ?? '0'}</strong> mg/L</span>
                            <span>Besi (Fe): <strong className="text-slate-200">{row.raw?.Besi ?? row.raw?.besi ?? '0'}</strong> mg/L</span>
                            <span>Nitrat: <strong className="text-slate-200">{row.raw?.Nitrat ?? row.raw?.nitrat ?? '0'}</strong> mg/L</span>
                            <span>E.Coli: <strong className="text-slate-200">{row.raw?.EColi ?? row.raw?.ecoli ?? 0}</strong> CFU</span>
                            <span>Coliform: <strong className="text-slate-200">{row.raw?.Coliform ?? row.raw?.coliform ?? 0}</strong> CFU</span>
                          </div>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="p-4 border-t border-slate-200 flex items-center justify-between bg-slate-50/50 flex-wrap gap-3">
            <p className="text-xs text-slate-500">
              Halaman {page} dari {totalPages} ({filtered.length} total baris)
            </p>
            <div className="flex gap-2">
              <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-200 bg-white disabled:opacity-40 hover:border-blue-400 hover:text-blue-600 transition-all">
                ← Sebelumnya
              </button>
              {Array.from({ length: Math.min(totalPages, 7) }, (_, i) => i + 1).map(p => (
                <button key={p} onClick={() => setPage(p)}
                  className={`w-8 h-8 rounded-lg text-xs font-bold transition-all ${page === p ? 'bg-blue-600 text-white shadow' : 'bg-white border border-slate-200 hover:border-blue-400 text-slate-600'
                    }`}>
                  {p}
                </button>
              ))}
              <button onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-200 bg-white disabled:opacity-40 hover:border-blue-400 hover:text-blue-600 transition-all">
                Berikutnya →
              </button>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
