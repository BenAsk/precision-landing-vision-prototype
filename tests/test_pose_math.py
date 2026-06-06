from precision_landing.pose import OffsetSmoother, command_from_camera_error, meters_to_cm


def test_meters_to_centimeters() -> None:
    assert meters_to_cm(0.15) == 15.0


def test_command_sign_convention_is_stable() -> None:
    command_x, command_y, command_z = command_from_camera_error(8.0, -3.0, 120.0)
    assert command_x == 8.0
    assert command_y == -3.0
    assert command_z < 0.0


def test_smoothing_reduces_jump_over_multiple_samples() -> None:
    smoother = OffsetSmoother(alpha=0.5)
    first = smoother.update((0.0, 0.0, 100.0))
    second = smoother.update((10.0, 0.0, 100.0))
    third = smoother.update((10.0, 0.0, 100.0))

    assert first[0] == 0.0
    assert second[0] == 5.0
    assert third[0] == 7.5
    assert third[0] < 10.0

