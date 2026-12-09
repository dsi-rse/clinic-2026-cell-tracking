"""Check enclosed-hole filling without filling open background gaps."""

import numpy as np

from cell_tracking.ultrack_2d import segment_with_watershed


def test_optional_hole_filling_preserves_open_background():
    """Fill a ring's interior while retaining a neighboring open notch."""
    image = np.zeros((1, 40, 60), dtype=np.float32)
    image[0, 5:25, 5:25] = 100
    image[0, 12:18, 12:18] = 0
    image[0, 5:25, 35:55] = 100
    image[0, 5:18, 43:47] = 0
    settings = {"smoothing_sigma": 0, "h_minima": 1, "minimum_object_size": 1}
    baseline = segment_with_watershed(image, **settings)
    filled = segment_with_watershed(image, **settings, fill_holes=True)
    explicit_baseline = segment_with_watershed(image, **settings, fill_holes=False)
    np.testing.assert_array_equal(baseline, explicit_baseline)
    assert not baseline[0, 15, 15]
    assert filled[0, 15, 15] > 0
    assert not filled[0, 12, 45]
    expected_foreground = image[0] > 0
    expected_foreground[12:18, 12:18] = True
    np.testing.assert_array_equal(filled[0] > 0, expected_foreground)
