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
