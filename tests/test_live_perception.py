"""Tests for the live-perception data model and frame decisions.

These avoid OpenCV and any camera: they only construct ``LandingFrame`` objects
and check the pure decision properties the bridge relies on. The module imports
cleanly without ``cv2`` because all OpenCV use is lazy.
"""

from precision_landing.live_perception import LandingFrame, describe_motion


def _frame(state="SEARCHING", x=None, y=None, z=None, cx=0.0, cy=0.0, cz=0.0):
    return LandingFrame(
        state=state, command_x_cm=cx, command_y_cm=cy, command_z_cm=cz,
        x_cm=x, y_cm=y, z_cm=z, yaw_deg=None, marker_detected=x is not None,
        stable_frames=0, fps=0.0, elapsed_s=0.0, notes="",
    )


def test_landing_ready_triggers_land() -> None:
    assert _frame(state="LANDING_READY").should_land is True


def test_other_states_do_not_land() -> None:
    for state in ("SEARCHING", "TARGET_ACQUIRED", "CENTERING", "DESCENDING", "ABORT_OR_RETRY"):
        assert _frame(state=state).should_land is False


def test_has_pose_requires_all_offsets() -> None:
    assert _frame(x=1.0, y=2.0, z=80.0).has_pose is True
    assert _frame(x=None, y=None, z=None).has_pose is False
    assert _frame(x=1.0, y=2.0, z=None).has_pose is False


def test_searching_frame_has_zero_command() -> None:
    # When searching, the controller emits no command -> bridge will hover.
    f = _frame(state="SEARCHING")
    assert (f.command_x_cm, f.command_y_cm, f.command_z_cm) == (0.0, 0.0, 0.0)


def test_describe_motion_directions() -> None:
    assert describe_motion(0.0, 0.0, 0.0) == "HOLD"
    assert "RIGHT" in describe_motion(0.0, 0.3, 0.0)
    assert "LEFT" in describe_motion(0.0, -0.3, 0.0)
    assert "FWD" in describe_motion(0.3, 0.0, 0.0)
    assert "BACK" in describe_motion(-0.3, 0.0, 0.0)
    assert "DOWN" in describe_motion(0.0, 0.0, 0.2)
    assert "UP" in describe_motion(0.0, 0.0, -0.2)
    # combined: target down-right while descending
    s = describe_motion(-0.1, 0.2, 0.1)
    assert "RIGHT" in s and "BACK" in s and "DOWN" in s
