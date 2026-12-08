CREATE TABLE stage_basins (
    code text PRIMARY KEY,
    rig_label text NOT NULL,
    target_limit_ml numeric(6,2) NOT NULL CHECK (target_limit_ml > 0),
    adjacent_limit_ml numeric(6,2) NOT NULL CHECK (adjacent_limit_ml >= target_limit_ml)
);
CREATE TABLE absorbent_cells (
    basin_code text NOT NULL REFERENCES stage_basins(code),
    code text NOT NULL,
    x smallint NOT NULL CHECK (x BETWEEN 0 AND 20),
    y smallint NOT NULL CHECK (y BETWEEN 0 AND 20),
    PRIMARY KEY (basin_code,code),
    UNIQUE (basin_code,x,y)
);
CREATE TABLE catchment_trials (
    ref text PRIMARY KEY,
    basin_code text NOT NULL REFERENCES stage_basins(code),
    old_baffle text NOT NULL CHECK (old_baffle IN ('north','east','south','west')),
    UNIQUE (ref,basin_code)
);
CREATE TABLE drop_samples (
    trial_ref text NOT NULL,
    basin_code text NOT NULL,
    cell_code text NOT NULL,
    ml numeric(6,2) NOT NULL CHECK (ml BETWEEN 0 AND 200),
    PRIMARY KEY (trial_ref,cell_code),
    FOREIGN KEY (trial_ref,basin_code) REFERENCES catchment_trials(ref,basin_code),
    FOREIGN KEY (basin_code,cell_code) REFERENCES absorbent_cells(basin_code,code)
);
