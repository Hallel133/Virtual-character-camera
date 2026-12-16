from vtrack.capture.camera import CameraDevice, is_virtual, resolve_camera

CAMS = [
    CameraDevice(0, "OBS Virtual Camera", 0, virtual=True),
    CameraDevice(1, "FaceTime HD Camera", 0),
    CameraDevice(2, "Logitech BRIO", 0),
]


def test_virtual_names():
    assert is_virtual("OBS Virtual Camera")
    assert is_virtual("NDI Webcam Video")
    assert not is_virtual("FaceTime HD Camera")
    assert not is_virtual("Integrated Camera")


def test_default_skips_virtual():
    assert resolve_camera(None, CAMS).name == "FaceTime HD Camera"


def test_by_index_and_digit_string():
    assert resolve_camera(2, CAMS).name == "Logitech BRIO"
    assert resolve_camera("0", CAMS).name == "OBS Virtual Camera"  # explicit choice is honoured
    assert resolve_camera(7, CAMS) is None


def test_by_name():
    assert resolve_camera("facetime", CAMS).index == 1
    assert resolve_camera("brio", CAMS).index == 2
    assert resolve_camera("nope", CAMS) is None


def test_only_virtual_cameras_still_returns_one():
    assert resolve_camera(None, CAMS[:1]).index == 0


def test_no_enumeration_trusts_index():
    assert resolve_camera(3, []).index == 3
    assert resolve_camera(None, []) is None
