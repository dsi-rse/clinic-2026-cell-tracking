# Ultrack notebooks

This directory contains interactive analysis specific to Ultrack. General
dataset inspection remains in `notebooks/verify_ctc_dataset_structure.ipynb`
because it also applies to the other tracking methods in the project.

Install the project in the active environment before running these notebooks
so they can import shared helpers from `src/cell_tracking/`:

```bash
python -m pip install -e .
```

## Workflow

1. `01_hela_raw_to_tracks.ipynb`
   - Load a small HeLa subset from raw `t*.tif` images.
   - Create foreground and contour maps from the raw intensities.
   - Compare the maps visually with sparse gold segmentation.
   - Run Ultrack segmentation, linking, and solving in separate cells.

2. `02_hela_stardist_benchmark.ipynb`
   - Set `SEQUENCE` to `"01"` or `"02"` and `RUN_MODE` to `"subset"` (a
     five-frame check) or `"full"` (the complete 92-frame sequence).
   - Generate instance labels with the pretrained StarDist
     `2D_versatile_fluo` model.
   - Inspect the labels against the sparse gold segmentation.
   - Convert labels to Ultrack foreground and contour inputs.
   - Export the result in CTC format for benchmark evaluation.

3. `03_mda231_raw_to_tracks.ipynb`
   - Run an exploratory three-frame 3D subset directly from the raw images.
   - Inspect middle z-slices, sparse gold slices, and Ultrack result labels.
   - Treat this as an additional experiment, not as a reproduction of the
     published U-Net benchmark.

4. `03_mda231_seq01_benchmark.ipynb`
   - Document the authors' published 3D U-Net foreground-and-boundary workflow.
   - Validate the official repository, pretrained checkpoint, raw sequence,
     and resulting CTC output.
   - Keep public-training evaluation separate from the published hidden-test
     benchmark values.

Planned follow-up: an optional `Fluo-N2DH-GOWT1` run if time permits.

The notebooks stay short: loading, comparison, plotting and run helpers live in
`src/cell_tracking/` (`raw_inputs.py`, `gold_comparison.py`, `notebook_plots.py`
and `ultrack_runs.py`). The full-sequence workflows are also available as
scripts under `scripts/ultrack/`.

Generated images, databases, Zarr arrays, model files, or other run outputs are not committed.

Before committing notebooks, clear bulky outputs and confirm that no private
credentials or identifying license information are present.
