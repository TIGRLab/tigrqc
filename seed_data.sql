-- Project related records
INSERT INTO projects(id, name, description, is_active) VALUES
    ('PREDICTS', 'Testing with PREDICTS', 'A test project', true),
    ('ANDT', 'Testing with ANDT', 'A datman style test project', true);

INSERT INTO sites(id, name, description) VALUES
    ('CMH', 'CAMH', 'CAMH scanner at college site');

INSERT INTO project_sites(project_id, site_id) VALUES
    ('PREDICTS', 'CMH');

-- Participant related records
INSERT INTO timepoints(id, project_id, site_id, subject_id, num, is_phantom) VALUES
    (1, 'PREDICTS', 'CMH', '00000212', 1, false),
    (2, 'PREDICTS', 'CMH', '00000212', 2, false);

INSERT INTO attempts(id, timepoint_id, num) VALUES
    (1, 1, 1),
    (2, 2, 1),
    (3, 1, 2);

INSERT INTO series(id, attempt_id, num, description) VALUES
    (1, 1, 4, 'Sag_MPRAGE_T1'),
    (2, 2, 4, 'Sag_MPRAGE_T1'),
    (3, 3, 8, 'Sag_MPRAGE_T1');

-- Dataset related records
INSERT INTO name_scheme_types(id, nickname, description, config) VALUES
    (1, 'datman', 'The datman naming convention (legacy)', '{"fields": {"project_id": "[^_]+", "site_id": "[^_]+", "subid": "(?!PHA)[^_]+", "pha_tag": "PHA", "pha_type": "[A-Z]{3}", "pha_id": "[0-9]{4,8}", "tp_num": "[^_]+", "attempt": "(?!MR)(?!SE)[^_]+", "tag": "[^_]+", "series": "[^_]+", "description": "[^_]+"}, "templates": {"short_id": "{project_id}_{site_id}_{subid}", "med_id": "{short_id}_{tp_num}", "long_id": "{med_id}_{attempt}", "pha_subfield": "{pha_type}{pha_id}", "pha_subid": "{pha_tag}_{pha_subfield}", "phantom_id": "{project_id}_{site_id}_{pha_subid}", "sub_fname": "{long_id}_{tag}_{series}_{description}", "pha_fname": "{phantom_id}_{tag}_{series}_{description}"}, "field_map": {"subid": "subject_id", "pha_subfield": "subject_id", "sub_fname": "fname", "pha_fname": "fname"}}'),
    (2, 'bids - sub-SITEID', 'The BIDS naming scheme, with scan site prefixed to IDs', '{"fields": {"site_id": "[A-Z]{3}", "subject_id": "[A-Z0-9]+", "tp_num": "[0-9]{2}", "data_type": "[a-z]*", "entities": "(?:[A-Za-z0-9]+-[A-Za-z0-9]+_)*", "suffix": "[A-Za-z0-9]+"}, "templates": {"subject": "sub-{site_id}{subject_id}", "session": "ses-{tp_num}", "fname": "{subject}_{session}_{entities}{suffix}"}}'),
    (3, 'bids - sub-STUDYSITEID', 'The BIDS naming scheme with study ID and scan site prefixed to IDs', '{"fields": {"study_id": "[A-Z]{3}[0-9]{2}", "site_id": "[A-Z]{3}", "subject_id": "[A-Z0-9]+", "tp_num": "[0-9]{2}", "data_type": "[a-z]*", "entities": "(?:[A-Za-z0-9]+-[A-Za-z0-9]+_)*", "suffix": "[A-Za-z0-9]+"}, "templates": {"subject": "sub-{study_id}{site_id}{subject_id}", "session": "ses-{tp_num}", "fname": "{subject}_{session}_{entities}{suffix}"}, "validation": [{"use": "validate_id_fields_match_expected_values", "scope": ["timepoint", "series"], "args": {"check_study": true, "check_site": true}}]}');

INSERT INTO dataset_types(id, name_scheme_id, nickname, description, config) VALUES
    (1, 1, 'Raw data - Datman', 'Raw scan data in datman format', '{"timepoint_dir": [["^{med_id}$", "^{phantom_id}$"]], "find": [{"label": "raw_scan", "pattern": ["^{sub_fname}.nii*", "^{pha_fname}.nii*"]}, {"label": "sidecar", "pattern": ["^{sub_fname}.json$", "^{pha_fname}.json$"]}, {"label": "bvec", "pattern": ["^{sub_fname}.bvec$", "^{pha_fname}.bvec$"]}, {"label": "bval", "pattern": ["^{sub_fname}.bval$", "^{pha_fname}.bval$"]}], "validation": [{"use": "validate_series_outputs", "scope": ["series"], "args": {"group_by": ["fname"], "required_labels": ["raw_scan", "sidecar"]}, "fail_message": "Missing nifti and/or sidecar for series."}]}'),
    (2, 2, 'Raw data - BIDs (site prefix)', 'Raw scan data in the BIDs format, with scan site prefixed to subject IDs', '{"timepoint_dir": [["^{subject}$"], ["^{session}$", "^{data_type}$"]], "append_path": [["^{data_type}$"]], "find": [{"label": "dataset_description", "scope": "dataset", "append_path": [], "pattern": "^dataset_description.json$"}, {"label": "raw_scan", "pattern": "^{fname}.nii*"}, {"label": "sidecar", "pattern": "^{fname}.json$", "load_vals": {"format": "json", "values": [{"keys": ["SeriesNumber"], "store": "series"}, {"keys": ["SeriesDescription"], "store": "description"}]}}, {"label": "bvec", "pattern": "^{fname}.bvec$"}, {"label": "bval", "pattern": "^{fname}.bval$"}]}'),
    (3, 1, 'Tech notes - Datman', 'MR tech notes stored in Datman organizational style', '{"timepoint_dir": [["^{long_id}$", "^{phantom_id}$"]], "find": [{"label": "tech_notes", "scope": ["timepoint"], "pattern": ["(?i:tech).*\\\\.pdf", ".*(?i:notes?)\\\\.pdf"]}]}');

INSERT INTO source_dirs(id, name_scheme_id, path) VALUES
    (1, 2, '/scratch/dawn/temp_stuff/tigrqc_testing/test_archive/PREDICTS/data/bids'),
    (2, 1, '/scratch/dawn/temp_stuff/tigrqc_testing/test_archive/PREDICTS/data/RESOURCES');

INSERT INTO files(id, source_dir_id, relative_path) VALUES
    (1, 1, 'dataset_description.json'),
    (2, 1, 'sub-CMH00000212/ses-01/anat/sub-CMH00000212_ses-01_T1w.json'),
    (3, 1, 'sub-CMH00000212/ses-01/anat/sub-CMH00000212_ses-01_T1w.nii.gz'),
    (4, 1, 'sub-CMH00000212/ses-02/anat/sub-CMH00000212_ses-02_T1w.json'),
    (5, 1, 'sub-CMH00000212/ses-02/anat/sub-CMH00000212_ses-02_T1w.nii.gz'),
    (6, 1, 'sub-CMH00000212/ses-01/anat/sub-CMH00000212_ses-01_run-02_T1w.json'),
    (7, 1, 'sub-CMH00000212/ses-01/anat/sub-CMH00000212_ses-01_run-02_T1w.nii.gz'),
    (8, 2, 'PRD01_CMH_00000212_01_01/MISC/Tech Notes 16648.pdf'),
    (9, 2, 'PRD01_CMH_00000212_01_02/MISC/20250520_Ex17556_PRED1MR_PRWJ121/TechNotes 17556.pdf'),
    (10, 2, 'PRD01_CMH_00000212_02_01/MISC/20261112_Ex20051_PRED1MR_PRWJ239/TechNotes 20051.pdf');

INSERT INTO datasets(id, source_dir_id, name_scheme_id, dataset_type_id, project_id, nickname, description) VALUES
    (1, 1, 2, 2, 'PREDICTS', 'raw data', 'PREDICTS raw bids data'),
    (2, 2, 1, 3, 'PREDICTS', 'tech notes', 'PREDICTS tech notes');

INSERT INTO dataset_subsets(id, dataset_id, timepoint_id, attempt_id, series_id, relative_path) VALUES
    (1, 1, 1, null, null, 'sub-CMH00000212/ses-01'),
    (2, 1, 2, null, null, 'sub-CMH00000212/ses-02'),
    (3, 2, 1, 1, null, 'PRD01_CMH_00000212_01_01'),
    (4, 2, 1, 3, null, 'PRD01_CMH_00000212_01_02'),
    (5, 2, 2, 2, null, 'PRD01_CMH_00000212_02_01');

INSERT INTO dataset_files(id, dataset_id, source_dir_id, file_id, dataset_subset_id, timepoint_id, attempt_id, series_id, label) VALUES
    (1, 1, 1, 1, null, null, null, null, 'dataset description'),
    (2, 1, 1, 2, 1, 1, 1, 1, 'sidecar'),
    (3, 1, 1, 3, 1, 1, 1, 1, 'nifti'),
    (4, 1, 1, 4, 2, 2, 2, 2, 'sidecar'),
    (5, 1, 1, 5, 2, 2, 2, 2, 'nifti'),
    (6, 1, 1, 6, 1, 1, 3, 3, 'sidecar'),
    (7, 1, 1, 7, 1, 1, 3, 3, 'nifti'),
    (8, 2, 2, 8, 3, 1, 1, null, 'tech notes'),
    (9, 2, 2, 9, 4, 2, 3, null, 'tech notes'),
    (10, 2, 2, 10, 5, 2, 2, null, 'tech notes');

INSERT INTO dataset_errors(id, dataset_id, dataset_subset_id, relative_path, error_message, ignored) VALUES
    (1, 1, 1, 'sub-CMH00000212/ses-01/anat/bad_file.txt', 'Invalid file name', false),
    (2, 1, null, 'sub-malformed', 'Invalid subject directory', false);
