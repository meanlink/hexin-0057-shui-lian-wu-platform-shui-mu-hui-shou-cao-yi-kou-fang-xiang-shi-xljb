CREATE TABLE baffle_moves (
    ref text PRIMARY KEY,
    trial_ref text NOT NULL UNIQUE,
    basin_code text NOT NULL,
    aim_cell text NOT NULL,
    moved_by text NOT NULL REFERENCES users(username),
    phase text NOT NULL DEFAULT 'awaiting_recheck'
        CHECK (phase IN ('awaiting_recheck','neighbor_spill','ready_for_release','released')),
    signed_by text REFERENCES users(username),
    FOREIGN KEY (trial_ref,basin_code) REFERENCES spill_surfaces(trial_ref,basin_code),
    FOREIGN KEY (trial_ref,aim_cell) REFERENCES spill_cells(trial_ref,cell_code),
    CHECK ((phase='released')=(signed_by IS NOT NULL))
);
CREATE TABLE baffle_rounds (
    move_ref text NOT NULL REFERENCES baffle_moves(ref),
    round_no smallint NOT NULL CHECK (round_no > 0),
    result text NOT NULL CHECK (result IN ('neighbor_spill','clear')),
    note text NOT NULL,
    operator text NOT NULL REFERENCES users(username),
    PRIMARY KEY (move_ref,round_no)
);
CREATE TABLE baffle_readings (
    move_ref text NOT NULL,
    round_no smallint NOT NULL,
    cell_code text NOT NULL,
    ml numeric(6,2) NOT NULL CHECK (ml BETWEEN 0 AND 200),
    PRIMARY KEY (move_ref,round_no,cell_code),
    FOREIGN KEY (move_ref,round_no) REFERENCES baffle_rounds(move_ref,round_no)
);
