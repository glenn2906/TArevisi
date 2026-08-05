import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  BarChart3, TrendingUp, Filter, Gauge, LogOut, RefreshCw,
  Droplets, Thermometer, Activity, ShieldCheck, ShieldAlert, ShieldX,
  Clock, Zap,
} from 'lucide-react'
import {
  PieChart, Pie, Cell, Tooltip as ReTooltip, Legend as ReLegend, ResponsiveContainer,
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ReferenceLine, BarChart, Bar,
} from 'recharts'
import Card from '../components/ui/Card'
import Button from '../components/ui/Button'
import { useAuth } from '../hooks/useAuth'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

// ── Palette & constants ──────────────────────────────────────────────────

const STATUS_COLORS = ['#22c55e', '#f59e0b', '#ef4444']
const STATUS_LABELS = ['Layak', 'Peringatan', 'Tidak Layak']
const RANGE_OPTIONS = [
  { value: '24h', label: '24 Jam' },
  { value: '7d',  label: '7 Hari' },
  { value: '30d', label: '30 Hari' },
]
const TAB_LIST = [
  { id: 'overview',    label: 'Overview',     icon: BarChart3 },
  { id: 'trend',       label: 'Tren',         icon: TrendingUp },
  { id: 'filtration',  label: 'Filtrasi',     icon: Filter },
  { id: 'performance', label: 'Performance',  icon: Gauge },
]

const LINE_COLORS = {
  ph:         '#6366f1',
  tds:        '#0ea5e9',
  turbidity:  '#f97316',
  temp:       '#10b981',
  inlet:      '#ef4444',
  outlet:     '#22c55e',
}


// ── Shared UI helpers ────────────────────────────────────────────────────

function StatCard({ icon: Icon, label, value, unit, color = 'text-primary' }) {
  return (
    <Card className="flex items-start gap-4">
      <div className={`p-2.5 rounded-xl bg-primary-fixed/30 ${color}`}>
        <Icon className="w-5 h-5" />
      </div>
      <div className="min-w-0">
        <p className="text-xs text-secondary truncate">{label}</p>
        <p className="text-xl font-bold text-on-surface leading-tight mt-0.5">
          {value ?? '—'}{unit && <span className="text-sm font-normal text-secondary ml-1">{unit}</span>}
        </p>
      </div>
    </Card>
  )
}

function RangeSelector({ value, onChange }) {
  return (
    <div className="inline-flex rounded-lg border border-outline-variant overflow-hidden">
      {RANGE_OPTIONS.map((opt) => (
        <button
          key={opt.value}
          onClick={() => onChange(opt.value)}
          className={`px-4 py-1.5 text-sm font-medium transition-colors ${
            value === opt.value
              ? 'bg-primary-container text-on-primary'
              : 'text-secondary hover:bg-surface-container'
          }`}
        >
          {opt.label}
        </button>
      ))}
    </div>
  )
}

function EmptyState({ message }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-secondary">
      <Activity className="w-12 h-12 mb-3 opacity-40" />
      <p className="text-sm">{message}</p>
    </div>
  )
}

function formatDatetime(val) {
  if (!val) return ''
  const d = new Date(val)
  return d.toLocaleString('id-ID', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
}


// ── Tab 1: Overview ──────────────────────────────────────────────────────

function OverviewTab({ authHeader }) {
  const [range, setRange]   = useState('24h')
  const [data, setData]     = useState(null)
  const [loading, setLoading] = useState(false)

  const fetchData = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch(`${API_URL}/api/admin/olap/summary?range=${range}`, { headers: authHeader })
      if (res.status === 401) return
      const json = await res.json()
      setData(json.data)
    } catch { /* silent */ }
    finally { setLoading(false) }
  }, [range, authHeader])

  useEffect(() => { fetchData() }, [fetchData])

  const pieData = data ? [
    { name: 'Layak',        value: Number(data.total_layak) || 0 },
    { name: 'Peringatan',   value: Number(data.total_peringatan) || 0 },
    { name: 'Tidak Layak',  value: Number(data.total_tidak_layak) || 0 },
  ] : []

  const hasPieData = pieData.some((d) => d.value > 0)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <RangeSelector value={range} onChange={setRange} />
        <button onClick={fetchData} disabled={loading} className="text-secondary hover:text-primary transition-colors">
          <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
        <StatCard icon={Droplets}     label="Avg pH"              value={data?.avg_ph}              color="text-indigo-500" />
        <StatCard icon={Activity}     label="Avg TDS"             value={data?.avg_tds}             unit="ppm" color="text-sky-500" />
        <StatCard icon={Filter}       label="Avg Turbidity"       value={data?.avg_turbidity}       unit="NTU" color="text-orange-500" />
        <StatCard icon={Gauge}        label="Avg Rejection Rate"  value={data?.avg_rejection_rate}  unit="%" color="text-emerald-500" />
        <StatCard icon={Thermometer}  label="Avg Temp"            value={data?.avg_temp}            unit="°C" color="text-teal-500" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pie chart */}
        <Card padding="lg">
          <h3 className="text-label-md font-semibold text-on-surface mb-4">Distribusi Status</h3>
          {hasPieData ? (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={55} outerRadius={90} paddingAngle={3} label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}>
                  {pieData.map((_, i) => <Cell key={i} fill={STATUS_COLORS[i]} />)}
                </Pie>
                <ReTooltip />
                <ReLegend />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState message="Belum ada data di rentang waktu ini" />
          )}
        </Card>

        {/* Filtration summary */}
        <Card padding="lg">
          <h3 className="text-label-md font-semibold text-on-surface mb-4">Efektivitas Filtrasi</h3>
          <div className="space-y-4 mt-6">
            <FiltrationMeter label="TDS Reduction" value={data?.avg_tds_reduction} />
            <FiltrationMeter label="Turbidity Reduction" value={data?.avg_turb_reduction} />
          </div>
          <div className="mt-6 pt-4 border-t border-outline-variant flex items-center justify-between text-sm">
            <span className="text-secondary">Total readings</span>
            <span className="font-semibold text-on-surface">{data?.total_readings ?? 0}</span>
          </div>
        </Card>
      </div>
    </div>
  )
}

function FiltrationMeter({ label, value }) {
  const pct = value != null ? Math.min(Math.max(value, 0), 100) : 0
  const color = pct >= 70 ? 'bg-emerald-500' : pct >= 40 ? 'bg-amber-500' : 'bg-red-500'
  return (
    <div>
      <div className="flex items-center justify-between mb-1.5">
        <span className="text-sm text-secondary">{label}</span>
        <span className="text-sm font-semibold text-on-surface">{value != null ? `${value}%` : '—'}</span>
      </div>
      <div className="h-2.5 bg-surface-container-high rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all duration-500 ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}


// ── Tab 2: Trend ─────────────────────────────────────────────────────────

function TrendTab({ authHeader }) {
  const [range, setRange]   = useState('24h')
  const [data, setData]     = useState([])
  const [loading, setLoading] = useState(false)

  const fetchData = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch(`${API_URL}/api/admin/olap/trend?range=${range}`, { headers: authHeader })
      if (res.status === 401) return
      const json = await res.json()
      setData((json.data || []).map((r) => ({ ...r, time: formatDatetime(r.full_datetime) })))
    } catch { /* silent */ }
    finally { setLoading(false) }
  }, [range, authHeader])

  useEffect(() => { fetchData() }, [fetchData])

  if (!data.length && !loading) return <EmptyState message="Belum ada data tren di rentang waktu ini" />

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <RangeSelector value={range} onChange={setRange} />
        <button onClick={fetchData} disabled={loading} className="text-secondary hover:text-primary transition-colors">
          <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* pH + Turbidity chart */}
      <Card padding="lg">
        <h3 className="text-label-md font-semibold text-on-surface mb-4">pH &amp; Turbidity per Jam</h3>
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e0e3e5" />
            <XAxis dataKey="time" tick={{ fontSize: 11 }} />
            <YAxis yAxisId="ph" domain={[5.5, 9.5]} tick={{ fontSize: 11 }} />
            <YAxis yAxisId="turb" orientation="right" tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend />
            <ReferenceLine yAxisId="ph" y={6.5} stroke="#ef4444" strokeDasharray="6 3" label={{ value: 'pH min 6.5', fontSize: 10, fill: '#ef4444' }} />
            <ReferenceLine yAxisId="ph" y={8.5} stroke="#ef4444" strokeDasharray="6 3" label={{ value: 'pH max 8.5', fontSize: 10, fill: '#ef4444' }} />
            <ReferenceLine yAxisId="turb" y={3} stroke="#f97316" strokeDasharray="6 3" label={{ value: 'Turb max 3 NTU', fontSize: 10, fill: '#f97316' }} />
            <Line yAxisId="ph" type="monotone" dataKey="avg_ph_out" name="pH" stroke={LINE_COLORS.ph} strokeWidth={2} dot={false} />
            <Line yAxisId="turb" type="monotone" dataKey="avg_turbidity_out" name="Turbidity (NTU)" stroke={LINE_COLORS.turbidity} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </Card>

      {/* TDS + Temp chart */}
      <Card padding="lg">
        <h3 className="text-label-md font-semibold text-on-surface mb-4">TDS &amp; Temperatur per Jam</h3>
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e0e3e5" />
            <XAxis dataKey="time" tick={{ fontSize: 11 }} />
            <YAxis yAxisId="tds" tick={{ fontSize: 11 }} />
            <YAxis yAxisId="temp" orientation="right" tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend />
            <Line yAxisId="tds" type="monotone" dataKey="avg_tds_out" name="TDS (ppm)" stroke={LINE_COLORS.tds} strokeWidth={2} dot={false} />
            <Line yAxisId="temp" type="monotone" dataKey="avg_temp_out" name="Temp (°C)" stroke={LINE_COLORS.temp} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </Card>

      {/* Status distribution per hour */}
      <Card padding="lg">
        <h3 className="text-label-md font-semibold text-on-surface mb-4">Distribusi Status per Jam</h3>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e0e3e5" />
            <XAxis dataKey="time" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend />
            <Bar dataKey="count_layak" name="Layak" fill={STATUS_COLORS[0]} stackId="s" />
            <Bar dataKey="count_peringatan" name="Peringatan" fill={STATUS_COLORS[1]} stackId="s" />
            <Bar dataKey="count_tidak_layak" name="Tidak Layak" fill={STATUS_COLORS[2]} stackId="s" />
          </BarChart>
        </ResponsiveContainer>
      </Card>
    </div>
  )
}


// ── Tab 3: Filtration ────────────────────────────────────────────────────

function FiltrationTab({ authHeader }) {
  const [range, setRange]   = useState('7d')
  const [data, setData]     = useState([])
  const [loading, setLoading] = useState(false)

  const fetchData = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch(`${API_URL}/api/admin/olap/filtration?range=${range}`, { headers: authHeader })
      if (res.status === 401) return
      const json = await res.json()
      setData((json.data || []).map((r) => ({ ...r, time: formatDatetime(r.full_datetime) })))
    } catch { /* silent */ }
    finally { setLoading(false) }
  }, [range, authHeader])

  useEffect(() => { fetchData() }, [fetchData])

  // Compute averages from the data
  const avgTdsReduction  = data.length ? (data.reduce((s, r) => s + (r.tds_reduction_pct || 0), 0) / data.length).toFixed(1) : null
  const avgTurbReduction = data.length ? (data.reduce((s, r) => s + (r.turbidity_reduction_pct || 0), 0) / data.length).toFixed(1) : null

  const filterStatus = (pct) => {
    const v = parseFloat(pct)
    if (isNaN(v)) return { label: 'N/A', icon: ShieldAlert, color: 'text-secondary', bg: 'bg-surface-container' }
    if (v >= 70) return { label: 'Filter Baik ✅', icon: ShieldCheck, color: 'text-emerald-600', bg: 'bg-emerald-50' }
    if (v >= 40) return { label: 'Perhatian ⚠️', icon: ShieldAlert, color: 'text-amber-600', bg: 'bg-amber-50' }
    return { label: 'Ganti Filter ❌', icon: ShieldX, color: 'text-red-600', bg: 'bg-red-50' }
  }

  const tdsStatus = filterStatus(avgTdsReduction)

  if (!data.length && !loading) return <EmptyState message="Belum ada data filtrasi di rentang waktu ini" />

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <RangeSelector value={range} onChange={setRange} />
        <button onClick={fetchData} disabled={loading} className="text-secondary hover:text-primary transition-colors">
          <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <StatCard icon={Activity} label="Avg TDS Reduction" value={avgTdsReduction} unit="%" color="text-sky-500" />
        <StatCard icon={Filter}   label="Avg Turbidity Reduction" value={avgTurbReduction} unit="%" color="text-orange-500" />
        <Card className="flex items-center gap-4">
          <div className={`p-2.5 rounded-xl ${tdsStatus.bg} ${tdsStatus.color}`}>
            <tdsStatus.icon className="w-5 h-5" />
          </div>
          <div>
            <p className="text-xs text-secondary">Status Filter</p>
            <p className={`text-lg font-bold ${tdsStatus.color}`}>{tdsStatus.label}</p>
          </div>
        </Card>
      </div>

      {/* TDS Inlet vs Outlet */}
      <Card padding="lg">
        <h3 className="text-label-md font-semibold text-on-surface mb-4">TDS: Inlet vs Outlet</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e0e3e5" />
            <XAxis dataKey="time" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="avg_tds_in" name="TDS Inlet" stroke={LINE_COLORS.inlet} strokeWidth={2} dot={false} />
            <Line type="monotone" dataKey="avg_tds_out" name="TDS Outlet" stroke={LINE_COLORS.outlet} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </Card>

      {/* Turbidity Inlet vs Outlet */}
      <Card padding="lg">
        <h3 className="text-label-md font-semibold text-on-surface mb-4">Turbidity: Inlet vs Outlet</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e0e3e5" />
            <XAxis dataKey="time" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend />
            <ReferenceLine y={3} stroke="#ef4444" strokeDasharray="6 3" label={{ value: 'Batas 3 NTU', fontSize: 10, fill: '#ef4444' }} />
            <Line type="monotone" dataKey="avg_turbidity_in" name="Turbidity Inlet" stroke={LINE_COLORS.inlet} strokeWidth={2} dot={false} />
            <Line type="monotone" dataKey="avg_turbidity_out" name="Turbidity Outlet" stroke={LINE_COLORS.outlet} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </Card>
    </div>
  )
}


// ── Tab 4: Performance ───────────────────────────────────────────────────

function PerformanceTab({ authHeader }) {
  const [benchmark, setBenchmark] = useState(null)
  const [perfLogs, setPerfLogs]   = useState([])
  const [loading, setLoading]     = useState(false)

  const runBenchmark = async () => {
    setLoading(true)
    try {
      const res = await fetch(`${API_URL}/api/admin/olap/performance`, { headers: authHeader })
      if (res.status === 401) return
      setBenchmark(await res.json())
    } catch { /* silent */ }
    finally { setLoading(false) }
  }

  const fetchLogs = useCallback(async () => {
    try {
      const res = await fetch(`${API_URL}/api/admin/olap/perf-logs`, { headers: authHeader })
      if (res.status === 401) return
      const json = await res.json()
      setPerfLogs(json.data || [])
    } catch { /* silent */ }
  }, [authHeader])

  useEffect(() => { fetchLogs() }, [fetchLogs])

  const chartData = benchmark ? [
    { name: 'OLTP (Raw)', ms: benchmark.oltp.duration_ms },
    { name: 'OLAP (Fact)', ms: benchmark.olap.duration_ms },
  ] : []

  return (
    <div className="space-y-6">
      {/* Run benchmark */}
      <div className="flex items-center gap-4">
        <Button onClick={runBenchmark} disabled={loading}>
          {loading ? (
            <span className="flex items-center gap-2"><RefreshCw className="w-4 h-4 animate-spin" /> Running...</span>
          ) : (
            <span className="flex items-center gap-2"><Zap className="w-4 h-4" /> Jalankan Benchmark</span>
          )}
        </Button>
        {benchmark && (
          <span className="text-sm font-semibold text-primary flex items-center gap-1">
            <Zap className="w-4 h-4" /> OLAP {benchmark.speedup_label}
          </span>
        )}
      </div>

      {benchmark && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Bar chart */}
          <Card padding="lg">
            <h3 className="text-label-md font-semibold text-on-surface mb-4">Query Time Comparison</h3>
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={chartData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#e0e3e5" />
                <XAxis type="number" tick={{ fontSize: 11 }} unit=" ms" />
                <YAxis type="category" dataKey="name" tick={{ fontSize: 12 }} width={100} />
                <Tooltip formatter={(v) => `${v} ms`} />
                <Bar dataKey="ms" name="Duration">
                  {chartData.map((_, i) => <Cell key={i} fill={i === 0 ? '#ef4444' : '#22c55e'} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </Card>

          {/* Result comparison */}
          <Card padding="lg">
            <h3 className="text-label-md font-semibold text-on-surface mb-4">Result Comparison</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-outline-variant">
                    <th className="text-left py-2 text-secondary font-medium">Metric</th>
                    <th className="text-right py-2 text-red-500 font-medium">OLTP</th>
                    <th className="text-right py-2 text-emerald-500 font-medium">OLAP</th>
                  </tr>
                </thead>
                <tbody className="text-on-surface">
                  <tr className="border-b border-outline-variant/50">
                    <td className="py-2">Duration</td>
                    <td className="py-2 text-right font-mono">{benchmark.oltp.duration_ms} ms</td>
                    <td className="py-2 text-right font-mono">{benchmark.olap.duration_ms} ms</td>
                  </tr>
                  <tr className="border-b border-outline-variant/50">
                    <td className="py-2">Avg pH</td>
                    <td className="py-2 text-right font-mono">{benchmark.oltp.result.avg_ph ?? '—'}</td>
                    <td className="py-2 text-right font-mono">{benchmark.olap.result.avg_ph ?? '—'}</td>
                  </tr>
                  <tr className="border-b border-outline-variant/50">
                    <td className="py-2">Avg TDS</td>
                    <td className="py-2 text-right font-mono">{benchmark.oltp.result.avg_tds ?? '—'}</td>
                    <td className="py-2 text-right font-mono">{benchmark.olap.result.avg_tds ?? '—'}</td>
                  </tr>
                  <tr>
                    <td className="py-2">Total Records</td>
                    <td className="py-2 text-right font-mono">{benchmark.oltp.result.total ?? '—'}</td>
                    <td className="py-2 text-right font-mono">{benchmark.olap.result.total ?? '—'}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* Performance logs table */}
      <Card padding="lg">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-label-md font-semibold text-on-surface flex items-center gap-2">
            <Clock className="w-4 h-4 text-secondary" /> Log Performa (24 jam)
          </h3>
          <button onClick={fetchLogs} className="text-secondary hover:text-primary transition-colors">
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
        {perfLogs.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-outline-variant">
                  <th className="text-left py-2 text-secondary font-medium">Type</th>
                  <th className="text-left py-2 text-secondary font-medium">Label</th>
                  <th className="text-right py-2 text-secondary font-medium">Avg (ms)</th>
                  <th className="text-right py-2 text-secondary font-medium">Min (ms)</th>
                  <th className="text-right py-2 text-secondary font-medium">Max (ms)</th>
                  <th className="text-right py-2 text-secondary font-medium">Count</th>
                </tr>
              </thead>
              <tbody className="text-on-surface">
                {perfLogs.map((row, i) => (
                  <tr key={i} className="border-b border-outline-variant/50">
                    <td className="py-2">
                      <span className={`inline-flex px-2 py-0.5 rounded text-xs font-medium ${
                        row.metric_type === 'olap_query'
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-red-100 text-red-700'
                      }`}>
                        {row.metric_type}
                      </span>
                    </td>
                    <td className="py-2 font-mono text-xs">{row.query_label}</td>
                    <td className="py-2 text-right font-mono">{row.avg_ms}</td>
                    <td className="py-2 text-right font-mono">{row.min_ms}</td>
                    <td className="py-2 text-right font-mono">{row.max_ms}</td>
                    <td className="py-2 text-right font-mono">{row.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState message="Belum ada log performa" />
        )}
      </Card>
    </div>
  )
}


// ── Main AdminPage ───────────────────────────────────────────────────────

export default function AdminPage() {
  const navigate = useNavigate()
  const { token, user, logout, authHeader } = useAuth()
  const [activeTab, setActiveTab] = useState('overview')

  // Redirect ke login jika tidak ada token
  useEffect(() => {
    if (!token) navigate('/login', { replace: true })
  }, [token, navigate])

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  if (!token) return null

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-2xl font-bold text-on-surface">Admin Panel</h1>
          <p className="text-sm text-secondary mt-0.5">
            Logged in as <span className="font-semibold text-primary">{user?.username || 'admin'}</span>
          </p>
        </div>
        <Button variant="secondary" onClick={handleLogout} className="gap-2">
          <LogOut className="w-4 h-4" />
          Logout
        </Button>
      </div>

      {/* Tab navigation */}
      <div className="border-b border-outline-variant">
        <nav className="flex gap-1 -mb-px overflow-x-auto">
          {TAB_LIST.map((tab) => {
            const active = activeTab === tab.id
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                  active
                    ? 'border-primary text-primary'
                    : 'border-transparent text-secondary hover:text-on-surface hover:border-outline-variant'
                }`}
              >
                <tab.icon className="w-4 h-4" />
                {tab.label}
              </button>
            )
          })}
        </nav>
      </div>

      {/* Tab content */}
      {activeTab === 'overview'    && <OverviewTab authHeader={authHeader} />}
      {activeTab === 'trend'       && <TrendTab authHeader={authHeader} />}
      {activeTab === 'filtration'  && <FiltrationTab authHeader={authHeader} />}
      {activeTab === 'performance' && <PerformanceTab authHeader={authHeader} />}
    </div>
  )
}
