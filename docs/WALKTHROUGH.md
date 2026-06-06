# Precision Landing Vision Prototype — Project Walkthrough

> A teaching guide to the precision-landing vision prototype. Read this top-to-bottom and you'll be able to explain the whole project in your own words — from a webcam frame to a simulated drone moving in Gazebo. File/line citations point at the exact code; for the newer flight-integration modules, citations use file + symbol names (which survive edits) rather than line numbers.

## What it is and why

This is a **companion-computer-style precision-landing prototype**: the kind of vision pipeline a small computer bolted to a drone would run to spot a landing pad and report exactly how far off-center it is — then *act* on it. A webcam looks at a printed **ArUco fiducial marker**, figures out where that marker sits in 3D relative to the camera in **centimeters**, decides what a lander *should* do to center and descend onto it (a small **state machine**), logs everything to CSV, and — this is the part that's new — feeds those decisions over **MAVLink** to **PX4** running in simulation, so a simulated **x500 quadcopter** actually flies the correction in **Gazebo** and **QGroundControl**.

The motivation is concrete: GPS alone isn't accurate enough to land a drone on a specific pad, so vision gives you centimeter-level targeting. The project began as a deliberately plain native-Windows + OpenCV webcam demo with no drone; the PX4/MAVLink simulation layer is now built and the loop is closed. ROS 2 and a Raspberry Pi companion port remain sketched-but-unbuilt stretch layers (`README.md`).

**Two halves.** The *perception half* (scripts `01`–`09`, native Windows) needs only Python + OpenCV. The *autopilot half* (PX4 SITL in WSL2 + the MAVLink bridge) takes the perception output and flies it. They run independently or together.

## High-level architecture

```text
        ┌─────────────────────── one-time setup ───────────────────────┐
        │  02 make marker ─► print          03 make chessboard ─► print │
        │  05 capture chessboard frames ─►  06 calibrate ─► camera_matrix│
        └──────────────────────────────────────────────────────────────┘
                                       │ (intrinsics on disk)
                                       ▼
 camera ─► 04 detect ─► 07 pose (cm) ─► 08 landing demo ──► data/runs/*.csv
                                          │  (state machine + command)      │
                                          └──────────────► 09 plot ─► *.png  │
                                                                             ▼
                        mavlink_landing_bridge.py
                  command (cm) ─► body-frame velocity setpoint (m/s)
                                       │
                                       ▼
                 PX4 SITL (WSL2) ─► Gazebo x500 + QGroundControl
```

Everything reusable lives in one package, `src/precision_landing/`. The numbered scripts `01`–`09` are thin **CLI front-ends** that call into the package; the bridge is a separate CLI that reuses the same package for live perception. That separation is the key design idea: the scripts/CLIs are disposable, the package holds the real logic, and the tests exercise the package.

| Package module | Responsibility |
|---|---|
| `camera.py` | Open the webcam, smooth FPS counter |
| `aruco.py` | Marker generation, detection, dictionary handling |
| `calibration.py` | Chessboard generation, camera calibration, load/save intrinsics |
| `pose.py` | Marker → centimeter pose, yaw, command, offset smoothing |
| `landing_logic.py` | The landing state machine |
| `logging_utils.py` | CSV telemetry schema + writer |
| `visualization.py` | On-frame text overlay and 3D axis drawing |
| `mavlink_offboard.py` | **Offboard control: pure command→velocity conversion + pymavlink streaming layer** |
| `live_perception.py` | **Live webcam → `LandingFrame` source the bridge consumes in real time** |

## The pipeline at a glance

The numbered scripts run roughly in order, each adding one capability:

1. **`01_camera_test.py`** — prove the webcam opens and streams (FPS overlay).
2. **`02_generate_marker.py`** — make the printable ArUco marker.
3. **`03_generate_chessboard.py`** — make the printable calibration chessboard.
4. **`04_detect_marker.py`** — detect the marker and draw its border/ID (no calibration needed).
5. **`05_capture_calibration_images.py`** — snap chessboard photos from many angles.
6. **`06_calibrate_camera.py`** — turn those photos into the camera's intrinsics + distortion.
7. **`07_pose_estimation.py`** — with intrinsics, report the marker's x/y/z in centimeters.
8. **`08_landing_offset_demo.py`** — pose + state machine + command + CSV logging together.
9. **`09_plot_run.py`** — chart a recorded run as a PNG.

Then `mavlink_landing_bridge.py` takes the landing commands — recorded or live — and flies them in PX4 SITL.

## Concepts you need to explain this

### Vision concepts

- **Fiducial / ArUco marker** — a printed black-and-white square encoding an integer ID; a *known-geometry* target a computer finds fast and unambiguously. This project uses dictionary `DICT_6X6_250`, marker **ID 23**, physical side **0.15 m** (`aruco.py:6`–`8`).
- **ArUco dictionary** — a family of marker patterns. `DICT_6X6_250` = a 6×6 bit grid with 250 valid IDs.
- **Camera intrinsics (camera matrix)** — your specific camera's optics (focal lengths, optical center) in pixels. Without them you can find a marker but can't convert pixels to distance.
- **Lens distortion** — coefficients modeling how the lens bends straight lines. Intrinsics + distortion together are what "calibration" produces.
- **Chessboard calibration** — show the camera a board of known square size from many angles; OpenCV solves for the intrinsics/distortion that best explain the images. Quality = **RMS reprojection error** (this repo's sample ~0.42 px — `calibration_report.json:7`).
- **Pose estimation / `solvePnP`** — from the four marker corners, the known marker size, and the intrinsics, OpenCV solves where the marker must be in 3D. Output: a **translation vector** (position) and **rotation vector** (orientation).
- **Camera frame & units** — x right, y **down**, z forward, origin at the camera; translation in meters, converted to cm (`pose.py:19`,`37`). **Yaw** is the marker's twist about the optical axis.

### Flight-integration concepts (the new layer)

- **MAVLink** — the lightweight messaging protocol drones, autopilots, and ground stations speak. The bridge uses it (via **pymavlink**) to talk to PX4.
- **PX4** — an open-source autopilot (flight-control "brain"). Here it runs as **SITL** (Software-In-The-Loop): the real flight stack, no hardware, with **Gazebo** providing simulated sensors and physics and a 3D view. **QGroundControl** is the operator's ground-station UI.
- **Offboard mode** — the PX4 flight mode where an *external* computer streams motion setpoints. PX4 requires a continuous setpoint stream (**> 2 Hz**) *before* it will enter and stay in offboard, which is why the bridge runs a background streaming thread.
- **Body-frame velocity setpoint** — instead of "go to GPS coordinate," the bridge commands "move right / forward / down at X m/s" *relative to the drone* (`MAV_FRAME_BODY_NED`: +x forward, +y right, +z **down**), sent as a `SET_POSITION_TARGET_LOCAL_NED` message with a type mask that selects velocity only.
- **Gain and clamp** — each landing command (in cm) is multiplied by a **gain** to get a velocity (m/s), then **clamped** to a maximum. The gain sets responsiveness; the clamp sets the worst case, so a bad detection can't command a violent dart. (`mavlink_offboard.py::body_velocity_from_command`.)
- **The big caveat** — the camera-frame→body-frame axis mapping is an *assumed, configurable convention* for a downward-facing camera, **not** a validated camera-to-body extrinsic calibration. This is a simulation demonstrator.

## Script-by-script deep dive

### `src/01_camera_test.py` — smoke-test the webcam
**For:** confirm the camera opens and streams. **In:** `--camera-index` (0), `--width`/`--height` (1280×720). **Out:** a live window with FPS overlay; `q` quits. **How:** `open_camera` grabs the device, a loop reads frames and overlays text (`01_camera_test.py:32`–`41`). FPS uses an exponential moving average (`camera.py:13`–`26`). **Note:** opens with the DirectShow backend (`cv2.CAP_DSHOW`), a Windows choice that avoids slow defaults (`camera.py:32`).

### `src/02_generate_marker.py` — make the marker to print
**For:** produce the printable target. **In:** `--marker-id` (23), `--dictionary`, `--pixels` (1000), `--output`. **Out:** `markers/aruco_6x6_250_id23.png`. **How:** look up the dictionary, render via `generateImageMarker` with a `drawMarker` fallback for older OpenCV (`aruco.py:52`–`61`). The printed black square must be 0.15 m wide unless overridden downstream.

### `src/03_generate_chessboard.py` — make the calibration board
**For:** produce the printable chessboard. **In:** `--columns`/`--rows` (9×6 **internal corners**), `--square-size-m` (0.024), `--dpi` (300). **Out:** `calibration/chessboard_9x6_24mm.png`. **How:** convert square size to pixels, paint alternating squares with a white quiet-zone border (`calibration.py:63`–`97`). **Subtlety:** "9×6" counts *internal corners* (→ 10×7 squares) and **must match** script `06` or calibration finds nothing (`calibration.py:83`–`84`).

### `src/04_detect_marker.py` — detect without calibration
**For:** verify the marker is recognized. **In:** camera + dictionary + expected `--marker-id`. **Out:** window drawing detected borders/IDs. **How:** `create_detector` → `detect_markers` → `draw_detections` (`aruco.py:32`–`68`). Needs *no* calibration — it just can't tell distance yet.

### `src/05_capture_calibration_images.py` — gather chessboard views
**For:** collect calibration photos. **In:** camera + `--output-dir`. **Out:** `calibration_NNN.png`; **space** saves, `q` quits (`05...:34`,`47`–`51`). Capture ≥10 varied views.

### `src/06_calibrate_camera.py` — compute intrinsics
**For:** turn photos into the camera model. **Out:** `camera_matrix.npy`, `dist_coeffs.npy`, `calibration_report.json`. **How:** build one 3D *object-points template* of the board corners (`calibration.py:111`–`113`), find+refine corners per image to sub-pixel (`:125`–`132`), then `cv2.calibrateCamera` solves intrinsics+distortion and returns the RMS error (`:139`). Needs ≥5 images with found corners or it raises (`:136`–`137`).

### `src/07_pose_estimation.py` — centimeter pose, live
**For:** report the marker's 3D offset. **Out:** window with marker ID, x/y/z in cm, yaw, and a 3D axis. **How:** load intrinsics (still detects but warns if missing — `07...:38`–`41`); `estimate_marker_pose` runs `estimatePoseSingleMarkers`, converts to cm, derives yaw via a Rodrigues `atan2` (`pose.py:23`–`46`).

### `src/08_landing_offset_demo.py` — the full perception loop
**For:** tie pose + decision + logging together; the perception centerpiece. **Out:** a rich overlay **and** `data/runs/run_TIMESTAMP.csv`. **How, per frame:** detect → estimate pose → optionally **smooth** offsets → `LandingController` → overlay → write CSV row (`08...:64`–`116`). Both *raw* and *smoothed* offsets are logged; smoothing is an EMA with `alpha=0.35` (`pose.py:60`–`76`); the CSV flushes every row so a crash still leaves a usable log (`logging_utils.py:67`–`69`). This script's CSV is exactly what the bridge's offboard mode replays.

### `src/09_plot_run.py` — visualize a run
**For:** chart a recorded CSV. **Out:** a 3-panel PNG (lateral x/y error, height z, x/y/z command vs. time) in `data/plots/` (`09...:30`–`52`). Pure pandas + matplotlib; no camera.

## The PX4/MAVLink bridge

`src/mavlink_landing_bridge.py` is the second CLI. It turns landing commands — recorded or live — into flight. It has **four modes**, layered from "no dependencies" to "real-time flight."

### Mode 1 — dry-run (default)
Replays a CSV and prints each row's state/command. No connection, standard library only — handy for inspecting a run (`mavlink_landing_bridge.py::run_dry`).

### Mode 2 — offboard (`--offboard`)
Connects to SITL, takes off, and replays a recorded CSV as **real offboard velocity setpoints**, moving the x500; lands on `LANDING_READY` (`::run_offboard`). This is the simplest way to see a known-good run fly.

### Mode 3 — live (`--live`)
Closes the loop in real time: the webcam detector feeds commands straight to setpoints. Two deliberate behaviors fix the obvious demo failure modes (`::run_live`):

- The camera window is live for the **whole** flight, *including the climb* — takeoff is folded into the main loop (climb via velocity setpoints) instead of a blocking call, so you can aim the webcam at the marker while it flies.
- It **won't auto-land until the marker has been acquired at least once.** Before first acquisition it just hovers; the `--abort-timeout` only applies *after* a prior acquisition. A slow line-up can't prematurely end the run.

### Mode 4 — preview (`--preview`)
Camera only — **no MAVLink, no flight.** Shows a red arrow from image center indicating which way the drone *would* move, so you can set the camera→body axis mapping (`--invert-right` / `--invert-forward`) safely on the ground. Correct config = arrow points *at* the marker (`::run_preview`, `live_perception.py::describe_motion`). Run this before every live demo.

### The offboard control core — `precision_landing/mavlink_offboard.py`

Two layers, separated so the math is testable without a vehicle:

- **`body_velocity_from_command(command_x_cm, command_y_cm, command_z_cm, cfg)`** — a *pure function*: camera-frame command (cm) → clamped body-NED velocity (m/s). vy (right) = `right_sign · gain_lateral · command_x`; vx (forward) = `forward_sign · gain_lateral · command_y`; vz (down) = `−gain_vertical · command_z` (a negative descent command → positive/down vz). Each axis is clamped via `_clamp` to the configured limits. No MAVLink, no I/O — this is what `tests/test_mavlink_offboard.py` pins down.
- **`OffboardBridge`** — the live layer. It imports `pymavlink` lazily, opens the connection, and runs a **background thread** that streams the current setpoint at `setpoint_rate_hz` (20 Hz, since PX4 needs > 2 Hz) plus a 1 Hz heartbeat, and reads `LOCAL_POSITION_NED` for altitude feedback. Helpers: `connect` (waits for heartbeat), `engage_offboard` (mode + arm), `takeoff` (velocity climb to target altitude), `set_body_velocity`, `land` (commands `MAV_CMD_NAV_LAND`), `close`. Setpoints are `SET_POSITION_TARGET_LOCAL_NED` in `MAV_FRAME_BODY_NED` with a velocity-only type mask.

### The live perception source — `precision_landing/live_perception.py`

Wraps the *exact same* webcam→ArUco→pose→state-machine pipeline as `08_landing_offset_demo.py` into an iterator: `LandingPerception.read()` returns one **`LandingFrame`** per camera frame (state, command, offsets, fps, the image). The bridge's live loop consumes these. Notable bits: OpenCV is imported lazily so the module imports without `cv2`; `LandingFrame.should_land` (state == `LANDING_READY`) and `.has_pose` drive the loop's land/hover decisions; `require_calibration=False` lets `--preview` show the camera even before calibration; `describe_motion(vx,vy,vz)` builds the preview HUD's "RIGHT/LEFT, FWD/BACK, DOWN/UP" readout.

*(The `ros2_ws/` tree's nodes — e.g. `landing_controller_node.py` — remain **scaffolds**: they declare publishers/topics but aren't wired to the core logic.)*

## The landing state machine

Lives entirely in `landing_logic.py:54`–`112`. Each frame, `LandingController.update(...)` takes "is the marker detected?", the x/y/z offsets, and elapsed time, and returns a state + command. Lateral error is `hypot(x, y)` (`landing_logic.py:73`). The bridge maps each frame's command into a velocity setpoint, so this table *is* the flight behavior.

| State | Entered when | Command issued |
|---|---|---|
| **SEARCHING** | No marker this frame (not lost long enough to abort) | none → hover |
| **TARGET_ACQUIRED** | Marker seen but **no pose** (e.g. calibration missing) | none → hover |
| **CENTERING** | Lateral error **> 10 cm** | move x/y toward center; z held |
| **DESCENDING** | Lateral error ≤ 10 cm but not yet stably centered | move x/y + descend (z = −5 cm step) |
| **LANDING_READY** | Lateral error **≤ 2.5 cm** for **≥10 frames** *and* z **≤ 100 cm** | none (hold) → bridge commands LAND |
| **ABORT_OR_RETRY** | Marker lost for **> 1.0 s** after being seen | none → hover |

**In words:** no marker → SEARCHING; lost past 1 s → ABORT_OR_RETRY (`:62`–`66`). Marker but no pose → TARGET_ACQUIRED (`:68`–`70`). With pose: far off → CENTERING (z frozen so it won't drop while mis-aligned — `:76`–`86`); closer → DESCENDING while counting "stable frames" under 2.5 cm (`:88`–`91`); tightly centered long enough and low enough → LANDING_READY (`:93`–`102`). Descent command is `−5 cm` only while z > 0 (`pose.py:49`–`57`).

## Configuration & tunables

### Perception
| Constant / flag | Value | Where |
|---|---|---|
| ArUco dictionary / ID / side | `DICT_6X6_250` / `23` / `0.15 m` | `aruco.py:6`–`8` |
| Chessboard corners / square | `9 × 6` / `0.024 m` | `03/06` args |
| Capture resolution / backend | `1280 × 720`, DirectShow | scripts; `camera.py:32` |
| Offset / FPS smoothing alpha | `0.35` / `0.12` | `pose.py:61`, `camera.py:9` |
| Centering / landing-ready threshold | `10.0` / `2.5 cm` | `landing_logic.py:10`–`11` |
| Max target-lost / min stable frames | `1.0 s` / `10` | `landing_logic.py:12`–`13` |
| Descent / final height | `100.0` / `20.0 cm` | `landing_logic.py:14`–`15` |
| Descent step | `−5.0 cm` | `pose.py:49` |

### Offboard / flight (all on `OffboardConfig`, many exposed as CLI flags)
| Constant / flag | Value | CLI flag |
|---|---|---|
| Lateral gain | `0.01` m/s per cm | `--gain-lateral` |
| Vertical gain | `0.02` m/s per cm | `--gain-vertical` |
| Max lateral speed | `1.0` m/s | `--max-speed` |
| Max descent / climb speed | `0.4` / `0.6` m/s | — |
| Setpoint stream rate | `20` Hz | — |
| Takeoff/hover altitude | `3.0` m (CLI default) | `--takeoff-alt` |
| Camera→body signs | `right=+1`, `forward=−1` | `--invert-right` / `--invert-forward` |
| Abort timeout (live) | `5.0` s | `--abort-timeout` |
| MAVLink connection | `udp:127.0.0.1:14540` | `--connection` |

## Running it against PX4 SITL

The full, verified setup (WSL2 + Gazebo + QGC, with the gotchas) is in **`docs/px4_sitl_setup.md`**. Short version, on Windows 11: install Ubuntu 24.04 in WSL2, run `scripts/setup_px4_sitl.sh` to clone/build PX4 SITL, launch `make px4_sitl gz_x500`, enable WSL2 mirrored networking so QGC and the bridge can reach SITL at `udp:127.0.0.1:14540`, then run the bridge in `--preview` (to set axis flags) and `--live`.

## Output formats

**Telemetry CSV** (one row per frame; schema in `logging_utils.py:9`–`27`): `timestamp_iso, elapsed_s, frame_idx, marker_detected, marker_id, x_error_cm, y_error_cm, z_cm, yaw_deg, raw_x_error_cm, raw_y_error_cm, state, command_x_cm, command_y_cm, command_z_cm, fps, notes`. Both `08...` and the bridge's `--live --log` write this schema (live runs land in `data/runs/live_*.csv`).

**Calibration outputs:** `camera_matrix.npy` + `dist_coeffs.npy` and a human-readable `calibration_report.json`.

**Plot:** a 3-panel PNG (lateral error / height / commands vs. time) in `data/plots/`.

## Tests

`pytest` from the repo root (pythonpath set in `pyproject.toml`). Four files, all runnable without a camera, pymavlink, or SITL:

- `test_landing_logic.py` — state-machine transitions.
- `test_pose_math.py` — smoothing and command math.
- `test_mavlink_offboard.py` — the command→velocity conversion: sign mapping (target-right→+vy, image-down→−vx, descend→+vz) and clamping at the speed limits.
- `test_live_perception.py` — `LandingFrame.should_land`/`has_pose` decisions and `describe_motion` direction labels.

These are the fastest way to confirm your mental model of both halves.

## Glossary

- **Intrinsics / camera matrix** — internal optics (focal lengths, optical center) in pixels.
- **Distortion coefficients** — model of how the lens bends straight lines.
- **Reprojection error (RMS)** — calibration quality score (pixel gap between detected and predicted corners).
- **PnP / `solvePnP`** — solving 3D pose from known points seen in 2D. **rvec/tvec** — its rotation/translation outputs. **Rodrigues** — rvec ↔ 3×3 matrix.
- **EMA** — `new = α·sample + (1−α)·old`; used for FPS and offset smoothing.
- **Camera frame** — x right, y down, z forward, origin at camera. **Body frame / NED** — drone-relative: x forward, y right, z **down**.
- **Fiducial** — a deliberately-placed visual reference marker.
- **MAVLink** — drone/ground-station messaging protocol. **pymavlink** — its Python library.
- **PX4 / SITL** — open-source autopilot / running it in software with no hardware.
- **Offboard mode** — PX4 mode that follows externally-streamed setpoints (needs > 2 Hz).
- **Setpoint** — a commanded target (here, a body-frame velocity). **Gain** — cm→m/s scale factor. **Clamp** — hard limit applied after the gain.
- **WSLg** — the WSL2 GUI layer that lets Gazebo's window show on Windows. **Mirrored networking** — WSL2 mode that shares `localhost` with Windows.

## Where to go deeper

- **Sign/frame conventions** — `pose.py:49`–`57` (camera-frame command) and `mavlink_offboard.py::body_velocity_from_command` (the body-frame mapping). The command is **not** a validated drone body-frame command without camera-to-body extrinsics — set the axis signs with `--preview` and the `--invert-*` flags.
- **Flight setup** — `docs/px4_sitl_setup.md` (the verified end-to-end guide), `docs/px4_plan.md`, `docs/wsl2_setup.md`.
- **The other stretch layers** — `docs/ros2_plan.md`, `docs/raspberry_pi_port.md`, `docs/calibration_guide.md`.
- **Tests as executable spec** — the four `tests/*.py` files pin the perception *and* offboard math.

### TBD — check with the author
- **`FINAL_HEIGHT_CM = 20.0`** is defined and stored on the controller (`landing_logic.py:15`,`45`) but never referenced in `update()`. Confirm whether LANDING_READY should require z ≤ 20 cm rather than the current ≤ 100 cm (`DESCENT_HEIGHT_CM`) gate.
- **`y_error_cm > 0` meaning** — "+y is downward" (OpenCV image convention). Worth confirming before anyone reads it as "up," especially since `forward_sign` then flips it for the body frame.
- **Camera→body axis mapping** — the defaults (`right=+1`, `forward=−1`) are an assumption for one webcam orientation, validated only by eye via `--preview`. A real mount needs a measured extrinsic, not invert flags.
- **Live round-trip unproven in CI** — the offboard/live MAVLink path is unit-tested in logic but its real-time round-trip should be exercised against a running SITL before being relied on.
