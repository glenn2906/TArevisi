const SIM_INTERVAL = 1500;

let simInterval = null;
let simTick = 0;
let isSimulating = false;
const channel = new BroadcastChannel('aquaguard_sim');

// Batas PERMENKES untuk generator
const LIMITS = {
  TURBIDITY_MAX: 3.0,
  PH_MIN: 6.5,
  PH_MAX: 8.5,
  MANGAN_MAX: 0.4,
  BESI_MAX: 0.3,
  NITRAT_MAX: 50,
};

function generateSensorData(tick) {
  const noise = (base, spread) => base + (Math.random() - 0.5) * spread;
  const phase = tick * 0.05;

  // Rotasi status kelayakan air setiap 10 detik
  // 0: Layak Minum, 1: Peringatan, 2: Tidak Layak Minum
  const statusCycle = Math.floor(Date.now() / 10000) % 3;

  const turbidity_in  = Math.max(1,    noise(6.0 + Math.sin(phase) * 3, 2.5));
  const ph_in         = Math.max(5.5,  Math.min(9, noise(7.0 + Math.cos(phase * 0.7) * 0.3, 0.4)));
  const tds_in        = Math.max(80,   noise(270 + Math.sin(phase * 0.5) * 40, 60));
  const temp_in       = Math.max(22,   Math.min(35, noise(28.5, 1.5)));
  
  let rr, turbidity_out, ph_out, tds_out, temp_out;
  // Parameter kimia & biologi SELALU konstan (tidak pernah berubah dalam simulasi)
  const mangan = 0.05;
  const besi = 0.04;
  const nitrat = 10.0;
  const ecoli = 0;
  const coliform = 0;

  if (statusCycle === 0) {
    // Layak Minum (Fuzzy: pH Normal, TDS Rendah, Kekeruhan Jernih) -> R1 (Sangat Layak)
    rr = Math.max(0.93, Math.min(0.98, noise(0.95, 0.02)));
    turbidity_out = Math.max(0.05, Math.min(1.0, noise(0.5, 0.1))); // Jernih
    ph_out = Math.max(7.0, Math.min(7.6, noise(7.3, 0.1))); // Normal
    tds_out = Math.max(10, Math.min(45, noise(25, 5))); // Rendah (<100)
    temp_out = temp_in + noise(0, 0.2);
  } else if (statusCycle === 1) {
    // Peringatan (Fuzzy: pH Normal, TDS Rendah, Kekeruhan Keruh) -> R2 (Layak)
    rr = Math.max(0.70, Math.min(0.74, noise(0.72, 0.02)));
    turbidity_out = Math.max(1.8, Math.min(2.8, noise(2.2, 0.1))); // Keruh (>1.5)
    ph_out = Math.max(7.0, Math.min(7.6, noise(7.3, 0.1))); // Normal
    tds_out = Math.max(10, Math.min(45, noise(25, 5))); // Rendah (<100)
    temp_out = temp_in + noise(0, 0.2);
  } else {
    // Tidak Layak Minum (Fuzzy: pH Asam, TDS Tinggi, Kekeruhan Keruh) -> R12 (Tidak Layak)
    rr = Math.max(0.50, Math.min(0.65, noise(0.58, 0.05)));
    turbidity_out = Math.max(3.5, Math.min(5.5, noise(4.5, 0.3))); // Keruh (>1.5)
    ph_out = Math.max(5.0, Math.min(6.2, noise(5.8, 0.1))); // Asam (<6.5)
    tds_out = Math.max(520, Math.min(650, noise(580, 20))); // Tinggi (>500)
    temp_out = temp_in + noise(0, 0.3);
  }

  return {
    Turbidity_In:  parseFloat(turbidity_in.toFixed(2)),
    pH_In:         parseFloat(ph_in.toFixed(2)),
    TDS_In:        parseFloat(tds_in.toFixed(1)),
    Temp_In:       parseFloat(temp_in.toFixed(1)),
    Turbidity_Out: parseFloat(turbidity_out.toFixed(2)),
    pH_Out:        parseFloat(ph_out.toFixed(2)),
    TDS_Out:       parseFloat(tds_out.toFixed(1)),
    Temp_Out:      parseFloat(temp_out.toFixed(1)),
    Mangan:        parseFloat(mangan.toFixed(4)),
    Besi:          parseFloat(besi.toFixed(4)),
    Nitrat:        parseFloat(nitrat.toFixed(2)),
    EColi:         parseInt(ecoli),
    Coliform:      parseInt(coliform),
    _sim: true,
  };
}

export function getSimStatus() {
  return isSimulating;
}

export function startSimEngine() {
  if (isSimulating) return;
  isSimulating = true;
  channel.postMessage({ type: 'sim_status', isSimulating: true });
  
  // Kirim data pertama langsung
  simTick += 1;
  channel.postMessage(generateSensorData(simTick));
  
  simInterval = setInterval(() => {
    simTick += 1;
    channel.postMessage(generateSensorData(simTick));
  }, SIM_INTERVAL);
}

export function stopSimEngine() {
  if (!isSimulating) return;
  isSimulating = false;
  clearInterval(simInterval);
  simInterval = null;
  channel.postMessage({ type: 'sim_status', isSimulating: false });
}
