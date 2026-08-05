import { useState, useEffect, useRef, useCallback } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  ReferenceLine
} from 'recharts'
import Button from '../components/ui/Button'
import Card from '../components/ui/Card'
import {
  CheckCircle2, AlertTriangle, AlertOctagon, Activity,
  RefreshCw, Droplet, Wifi, WifiOff, Radio, Play, Pause, FlaskConical
} from 'lucide-react'

const MAX_DATA_POINTS = 40
const WS_URL = 'ws://localhost:8000/ws/sensor'
const PING_INTERVAL = 20000

const LIMITS = {
  TURBIDITY_MAX: 3,
  PH_MIN: 6.5,
  PH_MAX: 8.5,
  MANGAN_MAX: 0.4,
  BESI_MAX: 0.3,
  NITRAT_MAX: 50
}

import { startSimEngine, stopSimEngine, getSimStatus } from '../utils/simEngine'
// Explainability Engine (Logika Fuzzy 18 Aturan)
function generateDiagnosis(data) {
  // 1. Cek Veto Mutlak Permenkes (Hanya untuk parameter kimia & biologi jika ada)
  const vetoes = [];
  if (data.EColi > 0) vetoes.push(`E. Coli (${data.EColi} CFU/100mL)`);
  if (data.Coliform > 0) vetoes.push(`Total Coliform (${data.Coliform} CFU/100mL)`);
  if (data.Mangan > LIMITS.MANGAN_MAX) vetoes.push(`Mangan (${data.Mangan?.toFixed(3)} mg/L, batas: 0.4)`);
  if (data.Besi > LIMITS.BESI_MAX) vetoes.push(`Besi/Fe (${data.Besi?.toFixed(3)} mg/L, batas: 0.3)`);
  if (data.Nitrat > LIMITS.NITRAT_MAX) vetoes.push(`Nitrat (${data.Nitrat} mg/L, batas: 50)`);

  if (vetoes.length > 0) {
    return {
      statusCode: 2,
      statusName: 'Tidak Layak Minum',
      pesan: `TIDAK LAYAK MINUM (VETO MUTLAK). Parameter kimia/biologi ${vetoes.join(' & ')} melanggar batas Permenkes No. 2 Tahun 2023.`,
    };
  }

  // 2. Klasifikasi Keanggotaan Logika Fuzzy (pH, TDS, Kekeruhan/Turbidity)
  let phCat = 'Normal';
  if (data.pH_Out < 6.5) phCat = 'Asam';
  else if (data.pH_Out > 8.5) phCat = 'Basa';

  let tdsCat = 'Rendah';
  if (data.TDS_Out >= 100 && data.TDS_Out <= 500) tdsCat = 'Sedang';
  else if (data.TDS_Out > 500) tdsCat = 'Tinggi';

  let turbCat = 'Jernih';
  if (data.Turbidity_Out > 1.5) turbCat = 'Keruh';

  // Matriks Keputusan Fuzzy 18 Aturan (Permutasi Penuh)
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

  const rr = data.TDS_In > 0 ? ((data.TDS_In - data.TDS_Out) / data.TDS_In) * 100 : null;

  let detailMsg = `Keputusan Fuzzy: pH ${phCat}, TDS ${tdsCat}, Kekeruhan ${turbCat} → Skor Kelayakan: ${decision.score} (${decision.label}).`;
  if (rr !== null) detailMsg += ` Rejection Rate: ${rr.toFixed(1)}%.`;

  return {
    statusCode: decision.status,
    statusName: statusNames[decision.status],
    pesan: `${statusNames[decision.status].toUpperCase()}. ${detailMsg}`,
  };
}

// Custom tooltip
const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload?.length) {
    return (
      <div className="bg-white/95 backdrop-blur border border-slate-200 rounded-lg shadow-lg p-2 text-xs">
        <p className="font-semibold text-slate-700 mb-1">{label}</p>
        {payload.map((p, i) => (
          <p key={i} style={{ color: p.color }} className="font-medium">
            {p.name}: {typeof p.value === 'number' ? p.value.toFixed(3) : p.value}
          </p>
        ))}
      </div>
    )
  }
  return null
}

// Status styles
const STATUS_STYLES = {
  0:    { border: 'border-emerald-500', bg: 'bg-emerald-50/60', icon: 'bg-emerald-100 text-emerald-600', text: 'text-emerald-700' },
  1:    { border: 'border-amber-500',   bg: 'bg-amber-50/60',   icon: 'bg-amber-100 text-amber-600',     text: 'text-amber-700' },
  2:    { border: 'border-red-500',     bg: 'bg-red-50/60',     icon: 'bg-red-100 text-red-600',         text: 'text-red-700' },
  null: { border: 'border-slate-300',  bg: '',                  icon: 'bg-slate-100 text-slate-400',     text: 'text-slate-400' },
}
const STATUS_ICONS = { 0: CheckCircle2, 1: AlertTriangle, 2: AlertOctagon, null: Droplet }

export default function Dashboard() {
  const [latestPrediction, setLatestPrediction] = useState(null)
  const [dataCount,        setDataCount]        = useState(0)
  const [chartData,        setChartData]        = useState([])
  const [wsStatus,         setWsStatus]         = useState('disconnected')
  const [mqttConnected,    setMqttConnected]    = useState(false)
  const [lastReceived,     setLastReceived]     = useState(null)
  const [isSimulating,     setIsSimulating]     = useState(getSimStatus())
  const [simSource,        setSimSource]        = useState(getSimStatus() ? 'sim' : null)
  const [nodesStatus,      setNodesStatus]      = useState({
    node1: { node_name: 'Node Sensor 1 (Inlet)', status: 'OFFLINE', seconds_ago: null, last_seen: null },
    node2: { node_name: 'Node Sensor 2 (Outlet)', status: 'OFFLINE', seconds_ago: null, last_seen: null },
  })

  const fetchNodesStatus = useCallback(() => {
    fetch('http://localhost:8000/api/nodes/status')
      .then(res => res.json())
      .then(data => {
        if (data && data.nodes) {
          setNodesStatus(prev => ({ ...prev, ...data.nodes }))
        }
      })
      .catch(err => console.error('Error fetching nodes status:', err))
  }, [])

  useEffect(() => {
    fetchNodesStatus()
    const interval = setInterval(fetchNodesStatus, 5000)
    return () => clearInterval(interval)
  }, [fetchNodesStatus])


  const wsRef          = useRef(null)
  const pingRef        = useRef(null)
  const simChannelRef  = useRef(null)  // BroadcastChannel → HistoryPage

  // ── Inti: proses satu data point (MQTT atau simulasi) ──
  const processData = useCallback((data) => {
    const { statusCode, statusName, pesan } = generateDiagnosis(data)
    setLatestPrediction({ statusCode, statusName, pesan, input_data: data })
    setLastReceived(new Date().toLocaleTimeString('id-ID'))
    setSimSource(data._sim ? 'sim' : 'mqtt')

    const timeLabel = new Date().toLocaleTimeString('id-ID', {
      hour: '2-digit', minute: '2-digit', second: '2-digit'
    })
    setChartData(prev => {
      const next = [...prev, {
        time:          timeLabel,
        in_turbidity:  data.Turbidity_In,
        in_ph:         data.pH_In,
        in_tds:        data.TDS_In,
        in_temp:       data.Temp_In,
        out_turbidity: data.Turbidity_Out,
        out_ph:        data.pH_Out,
        out_tds:       data.TDS_Out,
        out_temp:      data.Temp_Out,
        mangan:        data.Mangan,
        besi:          data.Besi,
        nitrat:        data.Nitrat,
      }]
      return next.length > MAX_DATA_POINTS ? next.slice(-MAX_DATA_POINTS) : next
    })
    setDataCount(prev => prev + 1)
  }, [])

  // ── WebSocket & MQTT ──
  const processMessage = useCallback((raw) => {
    try {
      const data = JSON.parse(raw)
      if (data.type === 'connection') {
        setMqttConnected(data.mqtt_connected)
        return
      }
      // Data MQTT real masuk → stop simulasi otomatis jika jalan
      if (getSimStatus()) {
        stopSimEngine()
      }
      processData(data)
    } catch (e) {
      console.error('Parse error:', e)
    }
  }, [processData])

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return
    setWsStatus('connecting')
    const ws = new WebSocket(WS_URL)

    ws.onopen = () => {
      setWsStatus('connected')
      pingRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send('ping')
      }, PING_INTERVAL)
    }

    ws.onmessage = (e) => processMessage(e.data)

    ws.onclose = () => {
      setWsStatus('disconnected')
      setMqttConnected(false)
      clearInterval(pingRef.current)
      setTimeout(() => {
        if (wsRef.current?.readyState !== WebSocket.OPEN) connect()
      }, 3000)
    }

    ws.onerror = () => setWsStatus('disconnected')

    wsRef.current = ws
  }, [processMessage])

  const disconnect = useCallback(() => {
    clearInterval(pingRef.current)
    wsRef.current?.close()
    wsRef.current = null
    setWsStatus('disconnected')
  }, [])

  useEffect(() => {
    connect()
    // Load data terbaru dari database MySQL agar tidak kosong saat baru buka
    fetch('http://localhost:8000/api/latest')
      .then(res => res.json())
      .then(data => {
        if (data && Object.keys(data).length > 0 && !latestPrediction) {
          processData(data)
        }
      })
      .catch(err => console.error('Error fetching latest reading:', err))

    return () => {
      clearInterval(pingRef.current)
      wsRef.current?.close()
    }
  }, [connect, processData])


  // ── BroadcastChannel untuk terima data simulasi dari simEngine ──
  useEffect(() => {
    simChannelRef.current = new BroadcastChannel('aquaguard_sim')
    simChannelRef.current.onmessage = (e) => {
      const data = e.data
      if (data.type === 'sim_status') {
        setIsSimulating(data.isSimulating)
        if (!data.isSimulating) setSimSource(null)
      } else if (data._sim) {
        processData(data)
      }
    }
    return () => simChannelRef.current?.close()
  }, [processData])

  // ── Simulasi sementara ──
  const toggleSim = useCallback(() => {
    if (isSimulating) {
      stopSimEngine()
    } else {
      startSimEngine()
    }
  }, [isSimulating])

  const handleReset = () => {
    stopSimEngine()
    setChartData([])
    setLatestPrediction(null)
    setDataCount(0)
    setLastReceived(null)
  }

  const latest = latestPrediction?.input_data
  const sc     = latestPrediction?.statusCode ?? null
  const styles = STATUS_STYLES[sc]
  const Icon   = STATUS_ICONS[sc]

  const chartPanels = [
    {
      title: 'Parameter Inlet (Air Baku)',
      subtitle: 'Turbidity_In, pH_In, TDS_In, Temp_In',
      lines: [
        { key: 'in_turbidity', name: 'Turbidity IN (NTU)', color: '#64748b', yAxisId: 'left' },
        { key: 'in_ph',        name: 'pH IN',              color: '#3b82f6', yAxisId: 'left' },
        { key: 'in_tds',       name: 'TDS IN (ppm)',       color: '#8b5cf6', yAxisId: 'left' },
        { key: 'in_temp',      name: 'Suhu IN (°C)',       color: '#f97316', yAxisId: 'right' },
      ],
      refLines: [],
      labelColor: 'bg-slate-500',
      labelTextColor: 'text-slate-500',
    },
    {
      title: 'Parameter Outlet (Air Bersih)',
      subtitle: 'Turbidity_Out, pH_Out, TDS_Out, Temp_Out',
      lines: [
        { key: 'out_turbidity', name: 'Turbidity OUT (NTU)', color: '#10b981', yAxisId: 'left' },
        { key: 'out_ph',        name: 'pH OUT',              color: '#6366f1', yAxisId: 'left' },
        { key: 'out_tds',       name: 'TDS OUT (ppm)',       color: '#a855f7', yAxisId: 'left' },
        { key: 'out_temp',      name: 'Suhu OUT (°C)',       color: '#f59e0b', yAxisId: 'right' },
      ],
      refLines: [
        { y: LIMITS.TURBIDITY_MAX, color: '#ef4444', label: 'Batas Turbidity 3 NTU', yAxisId: 'left' },
        { y: LIMITS.PH_MIN,        color: '#f97316', label: 'pH Min 6.5',            yAxisId: 'left' },
        { y: LIMITS.PH_MAX,        color: '#f97316', label: 'pH Max 8.5',            yAxisId: 'left' },
      ],
      labelColor: 'bg-emerald-500',
      labelTextColor: 'text-emerald-600',
    },
  ]

  // Badge status WS/MQTT
  const wsColor =
    wsStatus === 'connected'   ? 'bg-emerald-500' :
    wsStatus === 'connecting'  ? 'bg-amber-500' :
                                  'bg-red-500'
  const wsLabel =
    wsStatus === 'connected'   ? 'WebSocket Terhubung' :
    wsStatus === 'connecting'  ? 'Menghubungkan...' :
                                  'WebSocket Terputus'

  return (
    <div className="min-h-screen bg-slate-50 p-4 md:p-6 lg:p-8">
      <div className="max-w-[1440px] mx-auto flex flex-col gap-6">

        {/* ── Header ── */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-slate-900 tracking-tight">
              Dashboard Monitoring Real-Time
            </h1>
            <p className="text-slate-500 mt-1">
              Early Warning System Kualitas Air Minum — 1D-CNN & Permenkes No. 2 Tahun 2023
            </p>
          </div>
          <div className="flex items-center gap-3 flex-wrap">

            {/* WS Status badge */}
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-sm text-slate-600 font-medium shadow-sm">
              {isSimulating ? <FlaskConical className="w-4 h-4 text-amber-500" /> : (wsStatus === 'connected' ? <Wifi className="w-4 h-4 text-emerald-500" /> : <WifiOff className="w-4 h-4 text-red-400" />)}
              <span className={isSimulating ? 'text-amber-600' : (wsStatus === 'connected' ? 'text-emerald-600' : 'text-red-500')}>
                {isSimulating ? 'WS: Simulasi' : wsLabel}
              </span>
            </div>

            {/* MQTT badge */}
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-sm font-medium shadow-sm">
              <Radio className={`w-4 h-4 ${isSimulating ? 'text-amber-500' : 'text-blue-500'}`} />
              <span className={`flex items-center gap-1.5 ${isSimulating ? 'text-amber-600' : (mqttConnected ? 'text-emerald-600' : 'text-slate-400')}`}>
                <span className={`w-2 h-2 rounded-full ${isSimulating ? 'bg-amber-500' : (mqttConnected ? 'bg-emerald-500 animate-pulse' : 'bg-slate-300')}`} />
                MQTT {isSimulating ? 'Simulasi' : (mqttConnected ? 'Online' : 'Menunggu')}
              </span>
            </div>

            {/* Data count */}
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-sm text-slate-600 font-medium shadow-sm">
              <Activity className="w-4 h-4 text-blue-500" />
              <span>{dataCount} data diterima</span>
            </div>

            {/* Tombol Simulasi Sementara */}
            <Button
              variant={isSimulating ? 'primary' : 'outline'}
              onClick={toggleSim}
              className={`shadow-sm ${isSimulating ? 'bg-amber-500 hover:bg-amber-600 border-amber-500' : 'border-amber-400 text-amber-600 hover:bg-amber-50'}`}
            >
              {isSimulating
                ? <><Pause className="w-4 h-4 mr-2" /> Stop Simulasi</>
                : <><Play  className="w-4 h-4 mr-2" /> Simulasi Sementara</>
              }
            </Button>

            <Button variant="secondary" onClick={handleReset} className="shadow-sm">
              <RefreshCw className="w-4 h-4 mr-2" /> Reset
            </Button>
          </div>
        </div>

        {/* ── Banner Simulasi Sementara ── */}
        {isSimulating && (
          <div className="flex items-center gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-xl text-sm">
            <FlaskConical className="w-5 h-5 text-amber-500 shrink-0" />
            <div>
              <span className="font-bold text-amber-700">Mode Simulasi Sementara Aktif</span>
              <span className="text-amber-600 ml-2">— Data ini bukan data real. Fitur ini digunakan sementara sebelum perangkat IoT siap. Akan berhenti otomatis saat data MQTT nyata masuk.</span>
            </div>
            <span className="ml-auto flex items-center gap-1.5 text-amber-500 font-semibold text-xs">
              <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse" />
              LIVE SIM
            </span>
          </div>
        )}

        {/* ── Status Kesehatan Node Sensor 1 & Node Sensor 2 ── */}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Node 1 (Inlet) */}
          <div className={`p-4 rounded-xl border flex items-center justify-between shadow-sm transition-all ${
            nodesStatus.node1?.status === 'ONLINE' ? 'bg-emerald-50/70 border-emerald-200' : 'bg-red-50/70 border-red-200'
          }`}>
            <div className="flex items-center gap-3">
              <div className={`p-2.5 rounded-lg text-white ${nodesStatus.node1?.status === 'ONLINE' ? 'bg-emerald-500' : 'bg-red-500'}`}>
                <Radio className="w-5 h-5" />
              </div>
              <div>
                <h4 className="font-bold text-slate-800 text-sm">Node Sensor 1 (Inlet / Air Baku)</h4>
                <p className="text-xs text-slate-500 font-mono">Topic: <span className="bg-slate-200/60 px-1 py-0.5 rounded text-[11px]">aquaguard/sensor/node1</span></p>
              </div>
            </div>
            <div className="text-right">
              <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold ${
                nodesStatus.node1?.status === 'ONLINE' ? 'bg-emerald-100 text-emerald-700 border border-emerald-300' : 'bg-red-100 text-red-700 border border-red-300'
              }`}>
                <span className={`w-2 h-2 rounded-full ${nodesStatus.node1?.status === 'ONLINE' ? 'bg-emerald-500 animate-pulse' : 'bg-red-500'}`} />
                {nodesStatus.node1?.status === 'ONLINE' ? 'ONLINE' : 'OFFLINE'}
              </span>
              <p className="text-[11px] text-slate-400 mt-1">
                {nodesStatus.node1?.seconds_ago !== null && nodesStatus.node1?.seconds_ago < 99999
                  ? `${nodesStatus.node1.seconds_ago} detik lalu`
                  : 'Belum ada data'}
              </p>
            </div>
          </div>

          {/* Node 2 (Outlet) */}
          <div className={`p-4 rounded-xl border flex items-center justify-between shadow-sm transition-all ${
            nodesStatus.node2?.status === 'ONLINE' ? 'bg-emerald-50/70 border-emerald-200' : 'bg-red-50/70 border-red-200'
          }`}>
            <div className="flex items-center gap-3">
              <div className={`p-2.5 rounded-lg text-white ${nodesStatus.node2?.status === 'ONLINE' ? 'bg-emerald-500' : 'bg-red-500'}`}>
                <Radio className="w-5 h-5" />
              </div>
              <div>
                <h4 className="font-bold text-slate-800 text-sm">Node Sensor 2 (Outlet / Air Bersih)</h4>
                <p className="text-xs text-slate-500 font-mono">Topic: <span className="bg-slate-200/60 px-1 py-0.5 rounded text-[11px]">aquaguard/sensor/node2</span></p>
              </div>
            </div>
            <div className="text-right">
              <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold ${
                nodesStatus.node2?.status === 'ONLINE' ? 'bg-emerald-100 text-emerald-700 border border-emerald-300' : 'bg-red-100 text-red-700 border border-red-300'
              }`}>
                <span className={`w-2 h-2 rounded-full ${nodesStatus.node2?.status === 'ONLINE' ? 'bg-emerald-500 animate-pulse' : 'bg-red-500'}`} />
                {nodesStatus.node2?.status === 'ONLINE' ? 'ONLINE' : 'OFFLINE'}
              </span>
              <p className="text-[11px] text-slate-400 mt-1">
                {nodesStatus.node2?.seconds_ago !== null && nodesStatus.node2?.seconds_ago < 99999
                  ? `${nodesStatus.node2.seconds_ago} detik lalu`
                  : 'Belum ada data'}
              </p>
            </div>
          </div>
        </div>

        {simSource && (
          <div className={`text-xs font-semibold px-2 py-0.5 rounded-full w-fit ${
            simSource === 'sim' ? 'bg-amber-100 text-amber-700' : 'bg-blue-100 text-blue-700'
          }`}>
            {simSource === 'sim' ? '⚗ Data Simulasi' : '📡 Data MQTT Real'}
          </div>
        )}

        {/* ── Status Panel Utama ── */}
        <div className={`rounded-2xl border-l-8 shadow-md flex flex-col md:flex-row items-start md:items-center gap-4 md:gap-8 p-6 transition-all duration-500 ${styles.border} ${styles.bg} bg-white`}>
          <div className={`p-4 rounded-full shrink-0 ${styles.icon}`}>
            <Icon className="w-10 h-10" />
          </div>
          <div className="flex-1">
            <p className="text-xs font-bold uppercase tracking-widest text-slate-500 mb-1">
              Status Kelayakan Air
            </p>
            <h2 className={`text-3xl font-extrabold mb-2 ${styles.text}`}>
              {latestPrediction ? latestPrediction.statusName : 'MENUNGGU DATA IOT'}
            </h2>
            <p className="text-sm leading-relaxed text-slate-600 max-w-3xl">
              {latestPrediction
                ? latestPrediction.pesan
                : 'Sistem menunggu data dari perangkat IoT via MQTT. Perangkat IoT dapat mengirim ke topic aquaguard/sensor/node1 (Inlet) atau aquaguard/sensor/node2 (Outlet) di HiveMQ Cloud.'}

            </p>
            {lastReceived && (
              <p className="text-xs text-slate-400 mt-2">Data terakhir diterima: {lastReceived}</p>
            )}
          </div>
        </div>

        {/* ── Metrics Grid ── */}
        {latest && (
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
            {[
              { label: 'Turbidity IN',  val: latest.Turbidity_In?.toFixed(2),  unit: 'NTU', danger: latest.Turbidity_In > 20,   group: 'in' },
              { label: 'pH IN',         val: latest.pH_In?.toFixed(2),         unit: '',    danger: false,                       group: 'in' },
              { label: 'TDS IN',        val: latest.TDS_In?.toFixed(0),        unit: 'ppm', danger: false,                       group: 'in' },
              { label: 'Suhu IN',       val: latest.Temp_In?.toFixed(1),       unit: '°C',  danger: false,                       group: 'in' },
              { label: 'Turbidity OUT', val: latest.Turbidity_Out?.toFixed(2), unit: 'NTU', danger: latest.Turbidity_Out >= 3,   group: 'out' },
              { label: 'pH OUT',        val: latest.pH_Out?.toFixed(2),        unit: '',    danger: latest.pH_Out < 6.5 || latest.pH_Out > 8.5, group: 'out' },
              { label: 'TDS OUT',       val: latest.TDS_Out?.toFixed(0),       unit: 'ppm', danger: false,                       group: 'out' },
              { label: 'Suhu OUT',      val: latest.Temp_Out?.toFixed(1),      unit: '°C',  danger: false,                       group: 'out' },
            ].map((m, i) => (
              <Card key={i} padding="sm" className={`flex flex-col shadow-sm border-t-4 ${
                m.danger
                  ? 'border-t-red-500 bg-red-50'
                  : m.group === 'in'
                    ? 'border-t-slate-400'
                    : 'border-t-emerald-400'
              }`}>
                <span className="text-[10px] font-semibold text-slate-500 leading-tight mb-1">{m.label}</span>
                <div className="flex items-baseline gap-1 mt-auto">
                  <span className={`text-xl font-bold ${m.danger ? 'text-red-600' : 'text-slate-800'}`}>{m.val}</span>
                  <span className="text-xs text-slate-400">{m.unit}</span>
                </div>
              </Card>
            ))}
          </div>
        )}


        {/* ── 2 Grafik Real-Time ── */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {chartPanels.map((panel, pi) => (
            <div key={pi}>
              <div className="flex items-center gap-2 mb-3">
                <div className={`w-3 h-3 rounded-full ${panel.labelColor}`} />
                <span className={`text-xs font-bold uppercase tracking-widest ${panel.labelTextColor}`}>
                  {panel.title}
                </span>
              </div>
              <Card padding="lg" className="flex flex-col shadow-md h-[360px]">
                <div className="mb-3">
                  <h3 className="text-sm font-bold text-slate-800">{panel.title}</h3>
                  <p className="text-xs text-slate-400">{panel.subtitle}</p>
                </div>
                {chartData.length === 0 ? (
                  <div className="flex-1 flex flex-col items-center justify-center text-slate-300 gap-3">
                    <Radio className="w-8 h-8 animate-pulse" />
                    <span className="text-sm">Menunggu data MQTT...</span>
                  </div>
                ) : (
                  <div className="flex-1 w-full min-h-0">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chartData} margin={{ top: 5, right: 10, left: -24, bottom: 5 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                        <XAxis dataKey="time" tick={{ fontSize: 9, fill: '#94a3b8' }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                        <YAxis yAxisId="left"  tick={{ fontSize: 9, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
                        <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 9, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
                        <Tooltip content={<CustomTooltip />} cursor={{ stroke: '#cbd5e1', strokeWidth: 1 }} />
                        <Legend iconType="circle" wrapperStyle={{ fontSize: '10px' }} />
                        {panel.refLines?.map((rl, ri) => (
                          <ReferenceLine
                            key={ri}
                            y={rl.y}
                            yAxisId={rl.yAxisId || 'left'}
                            stroke={rl.color}
                            strokeDasharray="4 4"
                            strokeWidth={1.5}
                            label={{ value: rl.label, fill: rl.color, fontSize: 9 }}
                          />
                        ))}
                        {panel.lines.map((line, li) => (
                          <Line
                            key={li}
                            type="monotone"
                            dataKey={line.key}
                            name={line.name}
                            stroke={line.color}
                            strokeWidth={2}
                            dot={false}
                            isAnimationActive={false}
                            yAxisId={line.yAxisId || 'left'}
                          />
                        ))}
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>
            </div>
          ))}
        </div>

        {/* ── Info MQTT ── */}
        <Card padding="lg" className="shadow-sm border border-blue-100 bg-blue-50/50">
          <p className="text-xs font-bold uppercase tracking-wider text-blue-600 mb-3">Konfigurasi MQTT</p>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            {[
              { label: 'Broker',   val: 'broker.hivemq.com' },
              { label: 'Port',     val: '1883' },
              { label: 'Topic',    val: 'aquaguard/sensor' },
              { label: 'WS Bridge', val: 'ws://localhost:8000/ws/sensor' },
            ].map((item, i) => (
              <div key={i}>
                <span className="text-xs text-blue-400 font-semibold block">{item.label}</span>
                <code className="text-slate-700 font-mono text-xs">{item.val}</code>
              </div>
            ))}
          </div>
        </Card>

      </div>
    </div>
  )
}
