"""Tests for the pure offboard command->velocity conversion.

These intentionally avoid importing pymavlink or opening any connection - only
the math in ``body_velocity_from_command`` is exercised.
"""

from precision_landing.mavlink_offboard import OffboardConfig, body_velocity_from_command


def test_zero_command_is_zero_velocity() -> None:
    vx, vy, vz = body_velocity_from_command(0.0, 0.0, 0.0, OffboardConfig())
    assert (vx, vy, vz) == (0.0, 0.0, 0.0)


def test_target_to_the_right_moves_right() -> None:
    # command_x > 0 (target to the right) -> body +y (right), default right_sign=+1.
    _, vy, _ = body_velocity_from_command(50.0, 0.0, 0.0, OffboardConfig())
    assert vy > 0


def test_image_down_maps_backward_by_default() -> None:
    # command_y > 0 (image-down) -> body -x (backward) with default forward_sign=-1.
    vx, _, _ = body_velocity_from_command(0.0, 50.0, 0.0, OffboardConfig())
    assert vx < 0


def test_descent_command_is_downward_positive_vz() -> None:
    # command_z_cm negative means descend; body +z is down -> vz positive.
    _, _, vz = body_velocity_from_command(0.0, 0.0, -5.0, OffboardConfig())
    assert vz > 0


def test_lateral_velocity_is_clamped() -> None:
    cfg = OffboardConfig(gain_lateral=0.01, max_lateral_speed=1.0)
    # 100000 cm * 0.01 = 1000 m/s uncapped -> must clamp to max.
    _, vy, _ = body_velocity_from_command(100000.0, 0.0, 0.0, cfg)
    assert vy == cfg.max_lateral_speed


def test_descent_is_clamped_to_max_descent() -> None:
    cfg = OffboardConfig(gain_vertical=0.02, max_descent_speed=0.4)
    _, _, vz = body_velocity_from_command(0.0, 0.0, -100000.0, cfg)
    assert vz == cfg.max_descent_speed


def test_climb_is_clamped_to_max_climb() -> None:
    cfg = OffboardConfig(gain_vertical=0.02, max_climb_speed=0.6)
    # positive command_z -> negative (upward) vz, clamped to -max_climb_speed.
    _, _, vz = body_velocity_from_command(0.0, 0.0, 100000.0, cfg)
    assert vz == -cfg.max_climb_speed


def test_sign_inversion_flags() -> None:
    right_inverted = OffboardConfig(right_sign=-1.0)
    _, vy, _ = body_velocity_from_command(50.0, 0.0, 0.0, right_inverted)
    assert vy < 0

    forward_normal = OffboardConfig(forward_sign=1.0)
    vx, _, _ = body_velocity_from_command(0.0, 50.0, 0.0, forward_normal)
    assert vx > 0
