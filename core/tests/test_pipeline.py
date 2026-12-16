"""Integration test on real images. Skipped when the models are not cached
(set VTRACK_MODEL_DIR or run ``vtrack models`` first)."""

import os
from pathlib import Path

import numpy as np
import pytest

from vtrack.detect.models import MODELS, model_path

SAMPLES = Path(os.environ.get("VTRACK_SAMPLES", Path(__file__).parent / "data"))


def _models_cached() -> bool:
    try:
        for name in MODELS:
            model_path(name, download=False)
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _models_cached(), reason="MediaPipe models not cached")


@pytest.fixture(scope="module")
def portrait():
    cv2 = pytest.importorskip("cv2")
    p = SAMPLES / "portrait.jpg"
    if not p.exists():
        pytest.skip(f"{p} missing")
    return cv2.imread(str(p))


def test_tracker_on_portrait(portrait):
    from vtrack.config import TrackerConfig
    from vtrack.mathx import q_angle
    from vtrack.pipeline import Tracker

    # A cropped photo: the face's place in the frame says nothing about the camera.
    with Tracker(TrackerConfig(profile="upper", perspective_correction=False)) as tr:
        for i in range(5):
            frame = tr.process(portrait, i / 30)
    assert frame.confidence["face"] == 1.0
    assert {"head", "neck", "chest"} <= set(frame.bones)
    # frontal portrait: head close to neutral
    assert np.degrees(q_angle(frame.bones["head"])) < 15
    assert 0.0 <= frame.expressions["aa"] <= 1.0


def test_mirror_flips_yaw(portrait):
    from vtrack.config import TrackerConfig
    from vtrack.mathx import q_to_euler
    from vtrack.pipeline import Tracker

    yaws = []
    for mirror in (False, True):
        with Tracker(TrackerConfig(profile="face", mirror=mirror)) as tr:
            for i in range(3):
                tr.process(portrait, i / 30)
            yaws.append(q_to_euler(tr._face_hold.bones["head"])[1])
    assert np.sign(yaws[0]) == -np.sign(yaws[1])
