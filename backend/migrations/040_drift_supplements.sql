-- 校准槽换挡：溢图版本化、补测样本、复验单幂等与角格邻接
CREATE TABLE supplement_samples (
    trial_ref text NOT NULL,
    basin_code text NOT NULL,
    cell_code text NOT NULL,
    ml numeric(6,2) NOT NULL CHECK (ml BETWEEN 0 AND 200),
    added_by text NOT NULL REFERENCES users(username),
    added_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (trial_ref,cell_code),
    FOREIGN KEY (trial_ref,basin_code) REFERENCES catchment_trials(ref,basin_code),
    FOREIGN KEY (basin_code,cell_code) REFERENCES absorbent_cells(basin_code,code)
);

-- 先解除引用旧溢图主键/唯一键的外键
ALTER TABLE spill_cells DROP CONSTRAINT spill_cells_trial_ref_basin_code_fkey;
ALTER TABLE baffle_moves DROP CONSTRAINT baffle_moves_trial_ref_basin_code_fkey;
ALTER TABLE baffle_moves DROP CONSTRAINT baffle_moves_trial_ref_aim_cell_fkey;

-- 溢图从「每试验一张」改为「每试验多版本」，首版与原始冻结时刻对齐
ALTER TABLE spill_surfaces DROP CONSTRAINT spill_surfaces_trial_ref_basin_code_key;
ALTER TABLE spill_surfaces DROP CONSTRAINT spill_surfaces_pkey;
ALTER TABLE spill_surfaces ADD COLUMN version_no smallint NOT NULL DEFAULT 1;
ALTER TABLE spill_surfaces ADD COLUMN model_kind text NOT NULL DEFAULT 'ordinary_kriging'
    CHECK (model_kind IN ('ordinary_kriging','drift_universal_kriging'));
ALTER TABLE spill_surfaces ADD PRIMARY KEY (trial_ref,version_no);
ALTER TABLE spill_surfaces ALTER COLUMN version_no DROP DEFAULT;

ALTER TABLE spill_cells DROP CONSTRAINT spill_cells_pkey;
ALTER TABLE spill_cells ADD COLUMN version_no smallint NOT NULL DEFAULT 1;
ALTER TABLE spill_cells ADD PRIMARY KEY (trial_ref,version_no,cell_code);
ALTER TABLE spill_cells ADD CONSTRAINT spill_cells_surface_fkey
    FOREIGN KEY (trial_ref,version_no) REFERENCES spill_surfaces(trial_ref,version_no);
ALTER TABLE spill_cells ALTER COLUMN version_no DROP DEFAULT;

-- 挡片换位锚定溢图版本：目标格与版本一起回指对应版本的溢图格
ALTER TABLE baffle_moves ADD COLUMN surface_version smallint NOT NULL DEFAULT 1;
ALTER TABLE baffle_moves ADD CONSTRAINT baffle_moves_surface_cell_fkey
    FOREIGN KEY (trial_ref,surface_version,aim_cell)
    REFERENCES spill_cells(trial_ref,version_no,cell_code);
ALTER TABLE baffle_moves ALTER COLUMN surface_version DROP DEFAULT;

-- 同一补测重试不新增第二张复验单：轮次幂等键
ALTER TABLE baffle_rounds ADD COLUMN idempotency_key text;
ALTER TABLE baffle_rounds ADD CONSTRAINT baffle_rounds_idem_unique
    UNIQUE (move_ref,idempotency_key);
