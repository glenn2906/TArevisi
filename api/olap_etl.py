"""
api/olap_etl.py
ETL Scheduler: agregasi sensor_readings → fact_hourly_summary setiap jam.
Menggunakan APScheduler.
"""
import logging
from datetime import datetime, timedelta

from api.database import execute

logger = logging.getLogger(__name__)


def run_hourly_etl():
    """
    Agregasi data 1 jam sebelumnya dari sensor_readings ke fact_hourly_summary.
    Dipanggil otomatis setiap jam oleh APScheduler.
    """
    # Jam yang akan diagregasi (1 jam lalu, dibulatkan ke awal jam)
    now = datetime.now()
    last_hour = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    next_hour = last_hour + timedelta(hours=1)

    last_hour_str = last_hour.strftime("%Y-%m-%d %H:%M:%S")
    next_hour_str = next_hour.strftime("%Y-%m-%d %H:%M:%S")

    logger.info("[ETL] Mulai agregasi jam %s", last_hour_str)

    try:
        # 1. Cek apakah ada data di jam tersebut
        count_rows = execute(
            """
            SELECT COUNT(*) as cnt FROM sensor_readings
            WHERE created_at >= %s AND created_at < %s
            """,
            (last_hour_str, next_hour_str),
            fetch=True,
        )

        if not count_rows or count_rows[0]["cnt"] == 0:
            logger.info("[ETL] Tidak ada data di jam %s, skip.", last_hour_str)
            return

        # 2. Insert ke dim_time jika belum ada
        execute(
            """
            INSERT IGNORE INTO dim_time
            (full_datetime, hour_of_day, day_of_month, day_name,
             week_of_year, month_num, month_name, quarter, year_num, is_weekend)
            VALUES (%s,
                HOUR(%s), DAY(%s), DAYNAME(%s),
                WEEK(%s), MONTH(%s), MONTHNAME(%s),
                QUARTER(%s), YEAR(%s),
                DAYOFWEEK(%s) IN (1, 7))
            """,
            tuple([last_hour_str] * 10),
        )

        time_id_row = execute(
            "SELECT time_id FROM dim_time WHERE full_datetime = %s",
            (last_hour_str,),
            fetch=True,
        )
        if not time_id_row:
            logger.error("[ETL] time_id tidak ditemukan setelah insert dim_time")
            return
        time_id = time_id_row[0]["time_id"]

        # 3. Hitung agregasi dari OLTP
        agg = execute(
            """
            SELECT
                AVG(turbidity_in)  as avg_turbidity_in,
                AVG(ph_in)         as avg_ph_in,
                AVG(tds_in)        as avg_tds_in,
                AVG(temp_in)       as avg_temp_in,
                AVG(turbidity_out) as avg_turbidity_out,
                MIN(turbidity_out) as min_turbidity_out,
                MAX(turbidity_out) as max_turbidity_out,
                AVG(ph_out)        as avg_ph_out,
                MIN(ph_out)        as min_ph_out,
                MAX(ph_out)        as max_ph_out,
                AVG(tds_out)       as avg_tds_out,
                AVG(temp_out)      as avg_temp_out,
                AVG(rejection_rate) as avg_rejection_rate,
                AVG(fuzzy_score)   as avg_fuzzy_score,
                AVG(confidence)    as avg_confidence,
                SUM(CASE WHEN status_code = 0 THEN 1 ELSE 0 END) as count_layak,
                SUM(CASE WHEN status_code = 1 THEN 1 ELSE 0 END) as count_peringatan,
                SUM(CASE WHEN status_code = 2 THEN 1 ELSE 0 END) as count_tidak_layak,
                COUNT(*) as total_readings,
                AVG(tds_in)  as mean_tds_in,
                AVG(tds_out) as mean_tds_out,
                AVG(turbidity_in)  as mean_turb_in,
                AVG(turbidity_out) as mean_turb_out
            FROM sensor_readings
            WHERE created_at >= %s AND created_at < %s
            """,
            (last_hour_str, next_hour_str),
            fetch=True,
        )[0]

        # Hitung efektivitas filtrasi
        tds_reduction = None
        if agg["mean_tds_in"] and agg["mean_tds_in"] > 0:
            tds_reduction = round(
                (agg["mean_tds_in"] - agg["mean_tds_out"])
                / agg["mean_tds_in"]
                * 100,
                2,
            )

        turb_reduction = None
        if agg["mean_turb_in"] and agg["mean_turb_in"] > 0:
            turb_reduction = round(
                (agg["mean_turb_in"] - agg["mean_turb_out"])
                / agg["mean_turb_in"]
                * 100,
                2,
            )

        # 4. Insert ke fact_hourly_summary
        execute(
            """
            INSERT INTO fact_hourly_summary (
                time_id,
                avg_turbidity_in, avg_ph_in, avg_tds_in, avg_temp_in,
                avg_turbidity_out, min_turbidity_out, max_turbidity_out,
                avg_ph_out, min_ph_out, max_ph_out,
                avg_tds_out, avg_temp_out,
                avg_rejection_rate, tds_reduction_pct, turbidity_reduction_pct,
                count_layak, count_peringatan, count_tidak_layak,
                total_readings, avg_fuzzy_score, avg_confidence
            ) VALUES (
                %s,
                %s,%s,%s,%s,
                %s,%s,%s,
                %s,%s,%s,
                %s,%s,
                %s,%s,%s,
                %s,%s,%s,
                %s,%s,%s
            )
            """,
            (
                time_id,
                agg["avg_turbidity_in"],
                agg["avg_ph_in"],
                agg["avg_tds_in"],
                agg["avg_temp_in"],
                agg["avg_turbidity_out"],
                agg["min_turbidity_out"],
                agg["max_turbidity_out"],
                agg["avg_ph_out"],
                agg["min_ph_out"],
                agg["max_ph_out"],
                agg["avg_tds_out"],
                agg["avg_temp_out"],
                agg["avg_rejection_rate"],
                tds_reduction,
                turb_reduction,
                agg["count_layak"],
                agg["count_peringatan"],
                agg["count_tidak_layak"],
                agg["total_readings"],
                agg["avg_fuzzy_score"],
                agg["avg_confidence"],
            ),
        )

        logger.info(
            "[ETL] Selesai: %s readings → fact_hourly_summary jam %s",
            agg["total_readings"],
            last_hour_str,
        )

        # 5. Insert ke Star Schema Fact Per Node (fact_hourly_node_summary)
        node1_sk = execute("SELECT node_sk FROM dim_node WHERE node_id = 'node1'", fetch=True)
        if node1_sk:
            n1_sk = node1_sk[0]["node_sk"]
            execute(
                """
                INSERT INTO fact_hourly_node_summary (
                    time_id, node_sk,
                    avg_turbidity, min_turbidity, max_turbidity,
                    avg_ph, min_ph, max_ph,
                    avg_tds, min_tds, max_tds,
                    avg_temp, total_readings
                ) VALUES (
                    %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s
                ) ON DUPLICATE KEY UPDATE
                    avg_turbidity=VALUES(avg_turbidity), avg_ph=VALUES(avg_ph), avg_tds=VALUES(avg_tds)
                """,
                (
                    time_id, n1_sk,
                    agg["avg_turbidity_in"], agg["avg_turbidity_in"], agg["avg_turbidity_in"],
                    agg["avg_ph_in"], agg["avg_ph_in"], agg["avg_ph_in"],
                    agg["avg_tds_in"], agg["avg_tds_in"], agg["avg_tds_in"],
                    agg["avg_temp_in"], agg["total_readings"]
                )
            )

        node2_sk = execute("SELECT node_sk FROM dim_node WHERE node_id = 'node2'", fetch=True)
        if node2_sk:
            n2_sk = node2_sk[0]["node_sk"]
            execute(
                """
                INSERT INTO fact_hourly_node_summary (
                    time_id, node_sk,
                    avg_turbidity, min_turbidity, max_turbidity,
                    avg_ph, min_ph, max_ph,
                    avg_tds, min_tds, max_tds,
                    avg_temp, total_readings
                ) VALUES (
                    %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s
                ) ON DUPLICATE KEY UPDATE
                    avg_turbidity=VALUES(avg_turbidity), avg_ph=VALUES(avg_ph), avg_tds=VALUES(avg_tds)
                """,
                (
                    time_id, n2_sk,
                    agg["avg_turbidity_out"], agg["min_turbidity_out"], agg["max_turbidity_out"],
                    agg["avg_ph_out"], agg["min_ph_out"], agg["max_ph_out"],
                    agg["avg_tds_out"], agg["avg_tds_out"], agg["avg_tds_out"],
                    agg["avg_temp_out"], agg["total_readings"]
                )
            )

        logger.info("[ETL] Star Schema fact_hourly_node_summary terisi untuk Node 1 & Node 2!")

    except Exception as e:
        logger.error("[ETL] Gagal: %s", e, exc_info=True)


def start_etl_scheduler():
    """Mulai APScheduler untuk ETL setiap jam."""
    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler()
    # Jalankan 5 menit setelah setiap awal jam (misal 01:05, 02:05, ...)
    scheduler.add_job(run_hourly_etl, "cron", minute=5)
    scheduler.start()
    logger.info("[ETL] Scheduler aktif — agregasi setiap jam (menit ke-5).")
    return scheduler
