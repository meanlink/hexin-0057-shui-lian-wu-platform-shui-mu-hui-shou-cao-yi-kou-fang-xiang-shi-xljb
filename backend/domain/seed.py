"""Demo fixtures.

TRAY-EAST / SPLASH-09 keeps the original 3×3 nine-cell storyboard.
TRAY-LINEAR / SPLASH-12 is the recalibration bench: a 12×12 plate with 80
measured cells whose feed grows grid step by grid step along the horizontal
axis; the right-hand column truly receives 2.1 mL.
"""

LINEAR_BASIN = "TRAY-LINEAR"
LINEAR_TRIAL = "SPLASH-12"
LINEAR_MEASURED = 80
LINEAR_RIGHT_DOSE = 2.1
LINEAR_BASE_DOSE = 0.4


def _linear_measurements():
    cells = [(x, y) for x in range(12) for y in range(12)]
    # deterministic spread so the seed is reproducible without extra dependencies
    measured = sorted(
        cells, key=lambda point: (point[0] * 13 + point[1] * 7) % 101
    )[:LINEAR_MEASURED]
    slope = (LINEAR_RIGHT_DOSE - LINEAR_BASE_DOSE) / 11.0
    return {
        f"C{x:02d}{y:02d}": round(LINEAR_BASE_DOSE + slope * x, 2)
        for x, y in measured
    }


def seed(conn):
    conn.execute(
        """INSERT INTO stage_basins (code,rig_label,target_limit_ml,adjacent_limit_ml)
           VALUES ('TRAY-EAST','Model-stage return tray',2.0,3.5) ON CONFLICT (code) DO NOTHING""",
    )
    conn.execute(
        """INSERT INTO catchment_trials (ref,basin_code,old_baffle)
           VALUES ('SPLASH-09','TRAY-EAST','north') ON CONFLICT (ref) DO NOTHING""",
    )
    trial_measurements = {"C00": 0.5, "C01": 0.9, "C02": 1.3, "C10": 1, "C12": 2.1, "C20": 5.4, "C21": 7.1}
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO absorbent_cells (basin_code,code,x,y)
               VALUES ('TRAY-EAST',%s,%s,%s) ON CONFLICT (basin_code,code) DO NOTHING""",
            [(f"C{x}{y}", x, y) for x in range(3) for y in range(3)],
        )
        cursor.executemany(
            """INSERT INTO drop_samples (trial_ref,basin_code,cell_code,ml)
               VALUES ('SPLASH-09','TRAY-EAST',%s,%s) ON CONFLICT (trial_ref,cell_code) DO NOTHING""",
            list(trial_measurements.items()),
        )

    # 12×12 校准槽：80 格实测、剂量沿横轴逐格加大
    conn.execute(
        """INSERT INTO stage_basins (code,rig_label,target_limit_ml,adjacent_limit_ml)
               VALUES (%s,'Recalibration dosing bench',2.0,3.5)
           ON CONFLICT (code) DO NOTHING""",
        (LINEAR_BASIN,),
    )
    conn.execute(
        """INSERT INTO catchment_trials (ref,basin_code,old_baffle)
               VALUES (%s,%s,'east') ON CONFLICT (ref) DO NOTHING""",
        (LINEAR_TRIAL, LINEAR_BASIN),
    )
    linear = _linear_measurements()
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO absorbent_cells (basin_code,code,x,y)
                   VALUES (%s,%s,%s,%s) ON CONFLICT (basin_code,code) DO NOTHING""",
            [(LINEAR_BASIN, f"C{x:02d}{y:02d}", x, y)
             for x in range(12) for y in range(12)],
        )
        cursor.executemany(
            """INSERT INTO drop_samples (trial_ref,basin_code,cell_code,ml)
                   VALUES (%s,%s,%s,%s)
               ON CONFLICT (trial_ref,cell_code) DO NOTHING""",
            [(LINEAR_TRIAL, LINEAR_BASIN, code, ml) for code, ml in sorted(linear.items())],
        )
