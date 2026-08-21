"""
api/routes_admin.py
Endpoint REST untuk halaman admin:
- Readings history (OLTP)
- OLAP summary, trend, filtration analysis
- Performance benchmark
Semua endpoint require JWT admin token.
"""
import time

from fastapi import APIRouter, Depends, Query
from api.auth import get_current_admin
from api.database import execute

router = APIRouter(prefix="/api/admin", tags=["Admin"])
protect = Depends(get_current_admin)


# ── READINGS (OLTP) ───────────────────────────────────────────────────────


@router.get("/readings")
def get_readings(
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0),
    source: str = Query(None),
    status: int = Query(None),
    start_date: str = Query(None, description="Format YYYY-MM-DD"),
    end_date: str = Query(None, description="Format YYYY-MM-DD"),
    _: dict = protect,
):
    """Daftar semua pembacaan sensor dengan pagination & filter rentang tanggal."""
    where_clauses = ["1=1"]
    params = []

    if source:
        where_clauses.append("source = %s")
        params.append(source)
    if status is not None:
        where_clauses.append("status_code = %s")
        params.append(status)
    if start_date:
        where_clauses.append("created_at >= %s")
        params.append(f"{start_date.strip()[:10]} 00:00:00")
    if end_date:
        where_clauses.append("created_at <= %s")
        params.append(f"{end_date.strip()[:10]} 23:59:59")

    where_sql = " AND ".join(where_clauses)

    start = time.perf_counter()
    rows = execute(
        f"""
        SELECT id, source, created_at, status_code, status_name, confidence,
               method, rejection_rate, fuzzy_score,
               turbidity_in, ph_in, tds_in, temp_in,
               turbidity_out, ph_out, tds_out, temp_out,
               mangan, besi, nitrat, ecoli, coliform
        FROM sensor_readings
        WHERE {where_sql}
        ORDER BY created_at DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params) + (limit, offset),
        fetch=True,
    )
    duration_ms = (time.perf_counter() - start) * 1000

    execute(
        """
        INSERT INTO performance_logs (metric_type, query_label, duration_ms, row_count)
        VALUES (%s, %s, %s, %s)
        """,
        ("oltp_query", "readings_list", round(duration_ms, 2), len(rows)),
    )

    return {"data": rows, "count": len(rows), "query_ms": round(duration_ms, 2)}


@router.get("/readings/latest")
def get_latest_readings(n: int = Query(10, le=100), _: dict = protect):
    """N pembacaan terbaru."""
    rows = execute(
        "SELECT * FROM sensor_readings ORDER BY created_at DESC LIMIT %s",
        (n,),
        fetch=True,
    )
    return {"data": rows}


# ── OLAP ENDPOINTS ────────────────────────────────────────────────────────

_INTERVAL_MAP = {"24h": "24 HOUR", "7d": "7 DAY", "30d": "30 DAY"}


@router.get("/olap/summary")
def olap_summary(range: str = Query("24h"), _: dict = protect):
    """
    Ringkasan agregasi OLAP dari fact_hourly_summary.
    range: '24h' | '7d' | '30d'
    """
    interval = _INTERVAL_MAP.get(range, "24 HOUR")

    start = time.perf_counter()
    rows = execute(
        f"""
        SELECT
            COUNT(*) as total_hours,
            ROUND(AVG(avg_ph_out), 3)         as avg_ph,
            ROUND(AVG(avg_tds_out), 2)        as avg_tds,
            ROUND(AVG(avg_turbidity_out), 3)  as avg_turbidity,
            ROUND(AVG(avg_temp_out), 2)       as avg_temp,
            ROUND(AVG(avg_rejection_rate), 2) as avg_rejection_rate,
            ROUND(AVG(tds_reduction_pct), 2)  as avg_tds_reduction,
            ROUND(AVG(turbidity_reduction_pct), 2) as avg_turb_reduction,
            SUM(count_layak)       as total_layak,
            SUM(count_peringatan)  as total_peringatan,
            SUM(count_tidak_layak) as total_tidak_layak,
            SUM(total_readings)    as total_readings,
            ROUND(AVG(avg_fuzzy_score), 2)    as avg_fuzzy_score
        FROM fact_hourly_summary f
        JOIN dim_time t ON f.time_id = t.time_id
        WHERE t.full_datetime >= NOW() - INTERVAL {interval}
        """,
        fetch=True,
    )
    duration_ms = (time.perf_counter() - start) * 1000

    execute(
        """
        INSERT INTO performance_logs (metric_type, query_label, duration_ms, row_count)
        VALUES (%s, %s, %s, %s)
        """,
        ("olap_query", f"summary_{range}", round(duration_ms, 2), len(rows)),
    )

    return {
        "data": rows[0] if rows else {},
        "range": range,
        "query_ms": round(duration_ms, 2),
    }


@router.get("/olap/trend")
def olap_trend(range: str = Query("24h"), _: dict = protect):
    """Tren per jam dari fact table untuk grafik historis admin."""
    interval = _INTERVAL_MAP.get(range, "24 HOUR")

    rows = execute(
        f"""
        SELECT
            t.full_datetime,
            t.hour_of_day,
            t.day_name,
            f.avg_ph_out,
            f.avg_tds_out,
            f.avg_turbidity_out,
            f.avg_temp_out,
            f.avg_rejection_rate,
            f.tds_reduction_pct,
            f.turbidity_reduction_pct,
            f.count_layak,
            f.count_peringatan,
            f.count_tidak_layak,
            f.total_readings,
            f.avg_fuzzy_score
        FROM fact_hourly_summary f
        JOIN dim_time t ON f.time_id = t.time_id
        WHERE t.full_datetime >= NOW() - INTERVAL {interval}
        ORDER BY t.full_datetime ASC
        """,
        fetch=True,
    )
    return {"data": rows, "range": range}


@router.get("/olap/filtration")
def olap_filtration(range: str = Query("7d"), _: dict = protect):
    """Analisis efektivitas filtrasi (inlet vs outlet) dari fact table."""
    interval = _INTERVAL_MAP.get(range, "7 DAY")

    rows = execute(
        f"""
        SELECT
            t.full_datetime,
            f.avg_turbidity_in,  f.avg_turbidity_out, f.turbidity_reduction_pct,
            f.avg_ph_in,         f.avg_ph_out,
            f.avg_tds_in,        f.avg_tds_out,        f.tds_reduction_pct,
            f.avg_rejection_rate,
            f.total_readings
        FROM fact_hourly_summary f
        JOIN dim_time t ON f.time_id = t.time_id
        WHERE t.full_datetime >= NOW() - INTERVAL {interval}
          AND f.avg_tds_in IS NOT NULL
        ORDER BY t.full_datetime ASC
        """,
        fetch=True,
    )
    return {"data": rows, "range": range}


@router.get("/olap/performance")
def olap_performance(_: dict = protect):
    """
    Benchmark perbandingan query time OLTP vs OLAP.
    Jalankan query yang sama terhadap kedua sumber data,
    ukur durasinya, dan kembalikan hasilnya.
    """
    # ── Query OLTP (data mentah — makin banyak data makin lambat) ──
    start_oltp = time.perf_counter()
    oltp_rows = execute(
        """
        SELECT
            ROUND(AVG(ph_out), 3)        as avg_ph,
            ROUND(AVG(tds_out), 2)       as avg_tds,
            ROUND(AVG(turbidity_out), 3) as avg_turbidity,
            COUNT(*)                     as total
        FROM sensor_readings
        WHERE created_at >= NOW() - INTERVAL 7 DAY
        """,
        fetch=True,
    )
    oltp_ms = (time.perf_counter() - start_oltp) * 1000

    # ── Query OLAP (dari fact table — jauh lebih cepat) ──
    start_olap = time.perf_counter()
    olap_rows = execute(
        """
        SELECT
            ROUND(AVG(f.avg_ph_out), 3)        as avg_ph,
            ROUND(AVG(f.avg_tds_out), 2)       as avg_tds,
            ROUND(AVG(f.avg_turbidity_out), 3) as avg_turbidity,
            SUM(f.total_readings)              as total
        FROM fact_hourly_summary f
        JOIN dim_time t ON f.time_id = t.time_id
        WHERE t.full_datetime >= NOW() - INTERVAL 7 DAY
        """,
        fetch=True,
    )
    olap_ms = (time.perf_counter() - start_olap) * 1000

    # Simpan log
    execute(
        """
        INSERT INTO performance_logs (metric_type, query_label, duration_ms, row_count)
        VALUES (%s,%s,%s,%s), (%s,%s,%s,%s)
        """,
        (
            "oltp_query", "benchmark_7d", round(oltp_ms, 2), 1,
            "olap_query", "benchmark_7d", round(olap_ms, 2), 1,
        ),
    )

    speedup = round(oltp_ms / olap_ms, 1) if olap_ms > 0 else None

    return {
        "oltp": {
            "duration_ms": round(oltp_ms, 2),
            "result": oltp_rows[0] if oltp_rows else {},
        },
        "olap": {
            "duration_ms": round(olap_ms, 2),
            "result": olap_rows[0] if olap_rows else {},
        },
        "speedup_label": f"{speedup}x lebih cepat" if speedup else "N/A",
    }


@router.get("/olap/perf-logs")
def perf_logs(_: dict = protect):
    """Log performa query 24 jam terakhir."""
    rows = execute(
        """
        SELECT metric_type, query_label,
               ROUND(AVG(duration_ms), 2) as avg_ms,
               ROUND(MIN(duration_ms), 2) as min_ms,
               ROUND(MAX(duration_ms), 2) as max_ms,
               COUNT(*) as total
        FROM performance_logs
        WHERE created_at >= NOW() - INTERVAL 24 HOUR
        GROUP BY metric_type, query_label
        ORDER BY avg_ms DESC
        """,
        fetch=True,
    )
    return {"data": rows}


@router.get("/olap/nodes")
def olap_nodes_breakdown(range: str = Query("24h"), _: dict = protect):
    """
    Analitik OLAP per Node Sensor dari fact_hourly_node_summary JOIN dim_node JOIN dim_time.
    """
    interval = _INTERVAL_MAP.get(range, "24 HOUR")
    start = time.perf_counter()
    rows = execute(
        f"""
        SELECT 
            n.node_id,
            n.node_name,
            n.node_type,
            ROUND(AVG(f.avg_turbidity), 3) as avg_turbidity,
            ROUND(MIN(f.min_turbidity), 3) as min_turbidity,
            ROUND(MAX(f.max_turbidity), 3) as max_turbidity,
            ROUND(AVG(f.avg_ph), 2) as avg_ph,
            ROUND(AVG(f.avg_tds), 1) as avg_tds,
            ROUND(AVG(f.avg_temp), 1) as avg_temp,
            SUM(f.total_readings) as total_readings
        FROM fact_hourly_node_summary f
        JOIN dim_node n ON f.node_sk = n.node_sk
        JOIN dim_time t ON f.time_id = t.time_id
        WHERE t.full_datetime >= NOW() - INTERVAL {interval}
        GROUP BY n.node_id, n.node_name, n.node_type
        """,
        fetch=True
    )
    duration_ms = (time.perf_counter() - start) * 1000
    return {"data": rows, "query_ms": round(duration_ms, 2)}

