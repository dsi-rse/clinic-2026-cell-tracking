# Cluster job records

The committed scheduler summaries record the Slurm allocation and final state:

- [`sacct_tracking_2366742.txt`](sacct_tracking_2366742.txt) records the nine
  tracking-array tasks.
- [`sacct_evaluation_2366900.txt`](sacct_evaluation_2366900.txt) records the
  successful evaluation-recovery job.

The tracking tasks are marked `FAILED` because the original combined jobs
encountered duplicate macOS metadata files when evaluation began. Before that
failure, every task completed Ultrack and wrote a complete `01_RES` and
`run_report.json`. Evaluation job `2366900` scored those retained outputs
against the cleaned ground truth, and all nine passed CTC validation.

Raw stdout and stderr remain with the access-controlled cluster outputs
because they contain private storage paths and solver identity output. The
exact sanitized commands are preserved in `run_metadata.yaml`, and the Slurm
scripts are committed under `jobs/`.

