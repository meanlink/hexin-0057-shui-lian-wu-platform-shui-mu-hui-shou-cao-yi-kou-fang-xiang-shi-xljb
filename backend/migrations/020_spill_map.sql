CREATE TABLE spill_surfaces (
    trial_ref text PRIMARY KEY,
    basin_code text NOT NULL,
    sample_count smallint NOT NULL CHECK (sample_count >= 5),
    sample_digest char(64) NOT NULL,
    FOREIGN KEY (trial_ref,basin_code) REFERENCES catchment_trials(ref,basin_code),
    UNIQUE (trial_ref,basin_code)
);
CREATE TABLE spill_cells (
    trial_ref text NOT NULL,
    basin_code text NOT NULL,
    cell_code text NOT NULL,
    predicted_ml numeric(8,4) NOT NULL CHECK (predicted_ml >= 0),
    kriging_variance numeric(8,5) NOT NULL CHECK (kriging_variance >= 0),
    PRIMARY KEY (trial_ref,cell_code),
    FOREIGN KEY (trial_ref,basin_code) REFERENCES spill_surfaces(trial_ref,basin_code),
    FOREIGN KEY (basin_code,cell_code) REFERENCES absorbent_cells(basin_code,code)
);
