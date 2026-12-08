"""Check export recovery without constructing a stateful Tracker wrapper."""

import sys
from types import SimpleNamespace
from unittest.mock import Mock

from cell_tracking.ultrack_labels import export_label_tracks


def test_export_uses_persisted_configuration_without_tracker(tmp_path, monkeypatch):
    """A fresh process can export a solved database through functional APIs."""

    # A tiny table stand-in avoids needing pandas or a solver for this regression.
    class Tracks:
        """Represent the two columns and CSV export used by the exporter."""

        def __len__(self):
            return 1

        def __getitem__(self, key):
            return SimpleNamespace(nunique=lambda: 1)

        def to_csv(self, path, index):
            """Save a minimal track table."""
            path.write_text("track_id,t\n1,0\n")

    config = object()
    table = Tracks()
    fake = SimpleNamespace(
        to_tracks_layer=Mock(return_value=(table, {})),
        tracks_to_zarr=Mock(),
        to_ctc=Mock(),
    )
    monkeypatch.setitem(sys.modules, "ultrack", fake)
    summary = export_label_tracks(config, tmp_path, tmp_path / "01_RES")
    assert summary["unique_tracks"] == 1
    fake.to_tracks_layer.assert_called_once_with(config)
    fake.to_ctc.assert_called_once_with(tmp_path / "01_RES", config, overwrite=True)
    assert (tmp_path / "tracks.csv").exists()
