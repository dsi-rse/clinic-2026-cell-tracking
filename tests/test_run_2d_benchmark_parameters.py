"""Check reusable labels and the exposed CLS sweep parameters."""

from argparse import Namespace
from types import SimpleNamespace

from scripts.ultrack.run_2d_benchmark import configure_ultrack

SEGMENTATION_WORKERS = 3
MIN_AREA = 200
LINKING_WORKERS = 2
MAX_DISTANCE = 60.0
SOLVER_THREADS = 4
POWER = 6.0
DISAPPEAR_WEIGHT = -0.01


def test_configure_ultrack_applies_sweep_parameters(tmp_path):
    """Apply every exposed sweep value to the matching Ultrack section."""
    config = SimpleNamespace(
        data_config=SimpleNamespace(),
        segmentation_config=SimpleNamespace(),
        linking_config=SimpleNamespace(),
        tracking_config=SimpleNamespace(),
    )
    args = Namespace(
        output_dir=tmp_path,
        segmentation_workers=SEGMENTATION_WORKERS,
        min_area=MIN_AREA,
        linking_workers=LINKING_WORKERS,
        max_distance=MAX_DISTANCE,
        solver_threads=SOLVER_THREADS,
        solver="GUROBI",
        power=POWER,
        disappear_weight=DISAPPEAR_WEIGHT,
    )

    configure_ultrack(config, args)

    assert config.data_config.working_dir == tmp_path
    assert config.data_config.n_workers == 1
    assert config.segmentation_config.n_workers == SEGMENTATION_WORKERS
    assert config.segmentation_config.min_area == MIN_AREA
    assert config.linking_config.n_workers == LINKING_WORKERS
    assert config.linking_config.max_distance == MAX_DISTANCE
    assert config.tracking_config.n_threads == SOLVER_THREADS
    assert config.tracking_config.solver_name == "GUROBI"
    assert config.tracking_config.power == POWER
    assert config.tracking_config.disappear_weight == DISAPPEAR_WEIGHT
