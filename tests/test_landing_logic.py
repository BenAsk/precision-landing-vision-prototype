from precision_landing.landing_logic import LandingController, LandingState


def test_no_marker_returns_searching() -> None:
    controller = LandingController()
    output = controller.update(False, None, None, None, elapsed_s=0.0)
    assert output.state == LandingState.SEARCHING


def test_large_lateral_error_returns_centering() -> None:
    controller = LandingController()
    output = controller.update(True, 12.0, 0.0, 150.0, elapsed_s=0.1)
    assert output.state == LandingState.CENTERING
    assert output.command_x_cm == 12.0


def test_moderate_error_returns_descending() -> None:
    controller = LandingController()
    output = controller.update(True, 6.0, 3.0, 150.0, elapsed_s=0.1)
    assert output.state == LandingState.DESCENDING
    assert output.command_z_cm < 0


def test_error_under_threshold_for_stable_frames_returns_landing_ready() -> None:
    controller = LandingController(min_stable_frames=3, descent_height_cm=100.0)
    output = None
    for frame in range(3):
        output = controller.update(True, 1.0, 1.0, 80.0, elapsed_s=frame * 0.1)
    assert output is not None
    assert output.state == LandingState.LANDING_READY
    assert output.stable_frames == 3


def test_lost_target_longer_than_threshold_returns_abort_or_retry() -> None:
    controller = LandingController(max_target_lost_seconds=1.0)
    controller.update(True, 1.0, 1.0, 80.0, elapsed_s=0.0)
    output = controller.update(False, None, None, None, elapsed_s=1.1)
    assert output.state == LandingState.ABORT_OR_RETRY

