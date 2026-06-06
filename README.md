# Precision Landing Vision Prototype

A companion-computer-style precision-landing prototype that runs the full chain
from a webcam to a simulated autopilot:

```text
Logitech camera -> ArUco fiducial detection -> calibrated pose estimate
  -> centimeter offset -> landing state machine -> CSV logs / plots
  -> MAVLink offboard bridge -> PX4 SITL (Gazebo x500)
```

**Status: demo-ready.** The native-Windows OpenCV pipeline and the PX4 SITL
integration both work end to end. A printed ArUco marker in front of the webcam
drives a simulated x500 quadcopter to center over the target and descend, live,
in Gazebo and QGroundControl.

This started as a native-Windows OpenCV webcam demo; WSL2, PX4, and ROS 2 were
planned as later layers. Those layers are now built: the simulation loop is
closed, while ROS 2 and the Raspberry Pi port remain roadmap items.

## What works today

The prototype has two halves that can run independently or together.

The **perception half** (native Windows, scripts `01`–`09`) captures webcam
frames, detects an ArUco marker, estimates its pose against a calibrated camera,
runs a landing state machine, and logs centimeter offsets and commands to CSV
with optional plots. This needs only Python and OpenCV — no drone, no simulator.

The **autopilot half** (PX4 SITL in WSL2 + the MAVLink bridge) takes those
landing commands and flies them as real **offboard velocity setpoints** on a
simulated x500. It can replay a recorded run or close the loop in real time from
the live webcam detector. See `docs/px4_sitl_setup.md` for the complete setup.

## Repository layout

```text
src/
  01_camera_test.py .. 09_plot_run.py   # the webcam perception pipeline (run in order)
  mavlink_landing_bridge.py             # PX4/MAVLink bridge: dry-run / offboard / live / preview
  precision_landing/
    camera.py, aruco.py, calibration.py # capture, detection, intrinsics
    pose.py, landing_logic.py           # pose estimate + landing state machine
    logging_utils.py, visualization.py  # CSV telemetry + HUD overlay
    mavlink_offboard.py                 # offboard control core (pure conversion + pymavlink layer)
    live_perception.py                  # live webcam -> LandingFrame source
scripts/
  setup_px4_sitl.sh                     # one-command PX4 SITL bootstrap for WSL2 Ubuntu
docs/
  px4_sitl_setup.md                     # full WSL2 + Gazebo + bridge walkthrough (verified)
  px4_plan.md, wsl2_setup.md            # background plans
  calibration_guide.md, WALKTHROUGH.md  # perception how-tos
  ros2_plan.md, raspberry_pi_port.md    # roadmap
ros2_ws/                                # ROS 2 scaffold (stretch)
tests/                                  # pytest suite (perception + offboard math)
```

## Quickstart: the webcam demo (Windows)

```powershell
git clone <your-repo-url> precision-landing-vision-prototype
cd precision-landing-vision-prototype
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python src\01_camera_test.py
```

If script activation is blocked, run
`Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.

Then work through the pipeline:

```powershell
python src\02_generate_marker.py        # print markers/aruco_6x6_250_id23.png
python src\03_generate_chessboard.py     # print calibration/chessboard_9x6_24mm.png at 100%
python src\05_capture_calibration_images.py
python src\06_calibrate_camera.py --columns 9 --rows 6 --square-size-m 0.024
python src\08_landing_offset_demo.py     # live offsets + landing state -> data/runs/*.csv
python src\09_plot_run.py data\runs\run_TIMESTAMP.csv
```

The demo uses `DICT_6X6_250`, marker ID `23`, and a default marker side length of
`0.15 m`. Calibration writes `camera_matrix.npy`, `dist_coeffs.npy`, and a
report to `calibration/output/`. Calibration is camera-specific, so run steps
`05`–`06` for your own webcam before the pose/landing demos.

## Quickstart: PX4 SITL + the bridge

Full instructions are in `docs/px4_sitl_setup.md`. In short, on Windows 11:

1. Install **Ubuntu 24.04 LTS** in WSL2 (`wsl --install -d Ubuntu-24.04`) — not
   the newer default, which PX4 v1.17 hasn't been tested against.
2. Run the bootstrap script inside WSL2 Ubuntu — it clones PX4-Autopilot at the
   latest stable tag, installs the toolchain and Gazebo, and builds SITL:

   ```bash
   # from the repo root inside WSL2 Ubuntu:
   bash scripts/setup_px4_sitl.sh
   ```

3. Launch SITL: `cd ~/dev/PX4-Autopilot && make px4_sitl gz_x500`.
4. (Recommended) Enable WSL2 mirrored networking so QGroundControl on Windows
   auto-connects, and so the bridge can reach SITL at `udp:127.0.0.1:14540`.

The walkthrough also captures the gotchas this project hit and solved: the OSRF
Gazebo apt repo (`gz-harmonic`), the WSLg blank-window fix
(`QT_QPA_PLATFORM=xcb` / software rendering), and QGC connectivity via mirrored
networking plus a firewall rule.

## The MAVLink bridge

`src/mavlink_landing_bridge.py` has four modes:

**Dry run** (default) — replay a recorded CSV and print the command rows. No
connection, standard library only:

```bash
python src/mavlink_landing_bridge.py --csv data/runs/<run>.csv
```

**Offboard** (`--offboard`) — connect to SITL, take off, and replay a recorded
run as real offboard velocity setpoints, moving the x500; lands on
`LANDING_READY`:

```bash
python src/mavlink_landing_bridge.py --offboard --csv data/runs/<run>.csv \
    --connection udp:127.0.0.1:14540
```

**Live** (`--live`) — close the loop in real time: the webcam detector feeds
landing commands straight to offboard setpoints. The camera window stays open
for the whole flight (including the climb) so you can aim the webcam at the
marker, and it won't auto-land until the marker has been acquired at least once.
Run it on Windows (the webcam is a Windows device; mirrored networking makes
SITL reachable):

```powershell
python src\mavlink_landing_bridge.py --live --connection udp:127.0.0.1:14540
```

**Preview** (`--preview`) — camera only, no MAVLink and no flight. Shows a red
arrow indicating which way the drone *would* move, so you can set the
camera→body axis mapping (`--invert-right` / `--invert-forward`) safely on the
ground before arming anything. The arrow should point toward the marker.

Shared tuning flags: `--gain-lateral`, `--gain-vertical`, `--max-speed`,
`--takeoff-alt`, `--no-takeoff`, and the two `--invert-*` flags.

## Landing state machine

```text
SEARCHING -> TARGET_ACQUIRED -> CENTERING -> DESCENDING -> LANDING_READY
                                                        \-> ABORT_OR_RETRY
```

Default thresholds: centering at `10 cm`, landing-ready at `2.5 cm`, target-lost
timeout `1.0 s`, `10` stable frames required, descent height `100 cm`, final
height `20 cm`.

## Coordinate conventions and safety

The perception layer reports **camera-frame, target-relative** offsets:
`x_error_cm > 0` means the target is to the right of center, `y_error_cm`
follows the OpenCV image convention, and `z_cm` is the camera-to-marker
distance.

The bridge maps those to PX4 **body-frame** velocity setpoints
(`+x` forward, `+y` right, `+z` down) using an assumed, configurable convention
for a downward-facing camera. **This is not a validated camera-to-body extrinsic
calibration.** All velocities are clamped, and the conversion lives in
`src/precision_landing/mavlink_offboard.py` (`body_velocity_from_command`), unit
tested in `tests/test_mavlink_offboard.py`.

## Testing

```bash
pytest                 # from the repo root (pythonpath is set in pyproject.toml)
```

The suite covers the landing state machine, the pose math, the offboard
command→velocity conversion (signs and clamping), and the live-frame decision
logic — all without requiring a camera, pymavlink, or a running SITL.

## Limitations

This is a **simulation and bench prototype**, not flight-tested hardware. It
estimates camera-frame target-relative pose, not a fully calibrated drone-body
pose. A real landing would additionally require camera-to-body extrinsic
calibration, timestamp handling, estimator integration, failsafe behavior, and
controlled flight testing. The `2.5 cm` landing-readiness threshold is a project
threshold, not a validated real-world guarantee. The live bridge has been
verified in logic and structure but its real-time MAVLink round-trip should be
exercised against your own SITL before relying on it.

## Roadmap

ROS 2 integration is scaffolded under `ros2_ws/src/precision_landing/` (see
`docs/ros2_plan.md`), and a Raspberry Pi companion-computer port is planned in
`docs/raspberry_pi_port.md`.

## License

Released under the MIT License — see [`LICENSE`](LICENSE).
