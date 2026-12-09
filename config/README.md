# Configuration

| File | What it is | How it is used |
| --- | --- | --- |
| `data_paths.example.yaml` | Template listing the shared data, model and run locations on the cluster (`ctc_root`, `amanda_data_root`, `derived_data_root`, `model_root`, `run_root`) | Copy to `config/data_paths.yaml` (ignored by Git) and fill in the approved paths; see [UChicago data](../docs/uchicago-data.md) |
| `experiments/` | Not committed; created when a parameter plan is generated | `run_segmentation_parameters.py plan` writes its plan JSON here; see the [runner guide](../docs/ultrack/segmentation-parameter-runner.md) |
