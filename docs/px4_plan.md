# PX4 And MAVLink Plan

Goal: show how perception output would connect to an autopilot in simulation.

Official references:

- PX4 Gazebo simulation: https://docs.px4.io/main/en/sim_gazebo_gz/
- PX4 ROS 2 user guide: https://docs.px4.io/main/en/ros2/user_guide

PX4 simulation setup is a stretch layer. Keep it separate from the native OpenCV demo.

Concrete, ready-to-run setup: see `docs/px4_sitl_setup.md` and `scripts/setup_px4_sitl.sh` (WSL2 + Gazebo gz_x500, PX4 v1.17.0).

## Notes From Current PX4 Docs

PX4 Gazebo docs describe supported Gazebo versions for Ubuntu 22.04 and 24.04. PX4 ROS 2 docs also discuss Micro XRCE-DDS and frame convention differences between PX4 and ROS. Do not treat the camera-frame command from this prototype as a flight-ready body-frame command.

## Minimal Acceptance Test

1. Install PX4 development environment in WSL/Ubuntu.
2. Start PX4 SITL with Gazebo separately.
3. Confirm terminal telemetry or QGroundControl connection.
4. Run:

```bash
python src/mavlink_landing_bridge.py --csv data/runs/<run>.csv
```

The bridge currently replays command rows and prints the simulated command. It does not send flight commands.

