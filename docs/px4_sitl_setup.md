# PX4 SITL in WSL2 (Gazebo / x500)

This is the concrete setup for the PX4/MAVLink stretch layer described in
`docs/px4_plan.md`. It gets **PX4 SITL** (Software-In-The-Loop) running inside
**WSL2 Ubuntu** with the **Gazebo (`gz`) x500** quadcopter, so the landing
bridge (`src/mavlink_landing_bridge.py`) has a simulated autopilot to talk to.

Pinned to PX4 **v1.17.0** — the latest stable release (13 May 2026). SITL is a
separate layer from the native-Windows OpenCV webcam demo; nothing here is
required for that first milestone.

> **Verified working June 2026** on Windows 11 + WSL2. The path of least
> resistance, learned the hard way:
> 1. Use **Ubuntu 24.04 LTS**, not the `wsl --install` default (which is now
>    26.04 "Resolute", untested by PX4 v1.17 — see Step 1).
> 2. The bootstrap script auto-adds the OSRF Gazebo apt repo (fixes
>    `Unable to locate package gz-harmonic`).
> 3. Gazebo GUI under WSLg needs `QT_QPA_PLATFORM=xcb` (and possibly software
>    rendering) — see Troubleshooting.
> 4. QGroundControl needs WSL2 **mirrored networking** to connect — see Step 5.

## Prerequisites

- **Windows 11** is strongly recommended. Gazebo's GUI needs WSLg, which ships
  by default on Windows 11. On Windows 10 WSLg only exists in Insider builds —
  if you're on Win 10, run SITL **headless** (covered below).
- ~30 GB free disk and ideally 8 GB+ RAM allocated to WSL2.
- The first build downloads Gazebo assets and compiles the full stack: budget
  **15–40 minutes** depending on the machine.

## Step 1 — Install WSL2 + Ubuntu (Windows side)

Open **PowerShell as Administrator**. As of mid-2026 `wsl --install` defaults to
Ubuntu **26.04 "Resolute Raccoon"**, which is newer than PX4 v1.17's tested
targets (22.04 / 24.04) and causes toolchain/Gazebo package friction. Install
**Ubuntu 24.04 LTS** explicitly instead:

```powershell
wsl --install -d Ubuntu-24.04
```

(If it reports the distro isn't found: `wsl --update`, then `wsl -l --online`
for exact names.) **Reboot** if prompted. On first launch Ubuntu asks you to
create a username and password — this user must be a normal (non-root) sudo
user, which the PX4 setup script requires. Make 24.04 the default so later
commands target it:

```powershell
wsl --set-default Ubuntu-24.04
wsl --list --verbose          # confirm Ubuntu-24.04 is VERSION 2
```

You can remove an unwanted distro with `wsl --unregister <name>` (this
permanently deletes it — don't run it on anything you care about).

Verify you're on version 2:

```powershell
wsl --list --verbose
```

If the distro shows version 1, fix it:

```powershell
wsl --set-default-version 2
wsl --set-version Ubuntu 2
```

## Step 2 — Run the bootstrap script (inside WSL2 Ubuntu)

Open the **Ubuntu** terminal (Start menu → "Ubuntu", or run `wsl` from
PowerShell). Update the base system first:

```bash
sudo apt update && sudo apt upgrade -y
```

Clone this repo somewhere WSL can reach it. If it lives on the Windows side at,
say, `C:\path\to\precision-landing-vision-prototype`, WSL sees it under
`/mnt/c/path/to/precision-landing-vision-prototype`. Run the bootstrap script
from the repo root:

```bash
bash scripts/setup_px4_sitl.sh
```

> **Important — build location.** The script clones and builds PX4 into
> `~/dev/PX4-Autopilot` *inside the Linux filesystem*, **not** under `/mnt/c`.
> Building on the Windows-mounted drive is dramatically slower and can fail
> outright, so keep the heavy build tree in the Linux home directory. Only the
> small `scripts/` file is read from `/mnt/c`; that's fine.

The script will:

1. Clone PX4-Autopilot and check out the `v1.17.0` stable tag (with submodules).
2. Run PX4's official `Tools/setup/ubuntu.sh` to install the build + simulation
   toolchain (including Gazebo).
3. Build `make px4_sitl gz_x500`.

After `ubuntu.sh` installs new groups/permissions, it's good practice to restart
WSL once so they take effect. From **PowerShell**:

```powershell
wsl --shutdown
```

Then reopen Ubuntu. (If the script's build step already succeeded you don't need
to rebuild — just relaunch as in Step 3.)

Useful overrides:

```bash
# Toolchain only, skip the long build:
SKIP_BUILD=1 bash .../scripts/setup_px4_sitl.sh
# Pin a different stable tag:
PX4_TAG=v1.16.2 bash .../scripts/setup_px4_sitl.sh
```

## Step 3 — Launch SITL

```bash
cd ~/dev/PX4-Autopilot
make px4_sitl gz_x500
```

A Gazebo window opens (via WSLg) showing the x500 quadcopter, and the terminal
drops to a `pxh>` PX4 shell. Quick smoke test:

```text
pxh> commander takeoff
pxh> commander land
```

Headless (no GUI — lighter, and the only option on Windows 10):

```bash
HEADLESS=1 make px4_sitl gz_x500
```

## Step 4 — Connect the landing bridge

PX4 SITL exposes a MAVLink **offboard UDP link on `127.0.0.1:14540`** (plus a
GCS link on `14550` for QGroundControl). The simplest, most reliable setup is to
run the bridge **inside the same WSL2 instance** as SITL, so `127.0.0.1` just
works.

The bridge has two modes. Install the dep first (`pip install pymavlink`, now in
`requirements.txt`).

**Dry run** (default) — replays a CSV and prints command rows, no connection:

```bash
python3 src/mavlink_landing_bridge.py --csv data/runs/<run>.csv
```

**Offboard** (`--offboard`) — connects to SITL, takes off, and replays the run's
landing commands as real **offboard velocity setpoints**, actually moving the
x500; on `LANDING_READY` (or end of CSV) it commands an autonomous land:

```bash
python3 src/mavlink_landing_bridge.py --offboard \
    --connection udp:127.0.0.1:14540 \
    --csv data/runs/<run>.csv
```

Run it in a **second Ubuntu terminal** while SITL is up. Watch the x500 respond
in Gazebo/QGC. Useful flags: `--takeoff-alt`, `--gain-lateral`, `--max-speed`,
`--no-takeoff` (if already flying), and `--invert-forward` / `--invert-right` to
flip the camera→body axis mapping for your mount. Ctrl-C aborts and lands.

**Live** (`--live`) — closes the loop in real time: the webcam detector feeds
landing commands straight to offboard setpoints, no CSV. Because the webcam is a
native-Windows USB device, **run live mode on Windows** (PowerShell venv). Thanks
to mirrored networking, SITL is reachable at `udp:127.0.0.1:14540` from Windows:

```powershell
python src\mavlink_landing_bridge.py --live --connection udp:127.0.0.1:14540
```

The camera window is live for the **whole** flight, including the climb, so you
can aim the webcam at the marker while it flies — and it will **not** auto-land
until the marker has been acquired at least once, so a slow line-up won't end the
run. It climbs to `--takeoff-alt`, then tracks marker ID 23: it nudges the x500
to center over the marker, descends as it stabilizes, hovers if the target is
lost (landing only `--abort-timeout` seconds *after a prior acquisition*), and
lands on `LANDING_READY`. Requires a completed
camera calibration (it refuses to fly without cm-accurate offsets). Add `--log`
to also record a `data/runs/live_*.csv`, `--no-window` to skip the preview, and
the same gain/axis flags as offboard mode. Press `q` in the window to land.

**Preview** (`--preview`) — before flying, sort out the camera→body axis mapping
safely on the ground. No MAVLink, no flight: it shows the webcam with a red arrow
from image center pointing the way the drone *would* move.

```powershell
python src\mavlink_landing_bridge.py --preview
```

Hold the marker in view. If the arrow points **toward** the marker, the mapping
is correct. If it points away, add `--invert-right` and/or `--invert-forward`
until it points at the marker, then use those same flags in `--live`. Preview
works without calibration (it just won't draw the arrow until offsets exist).

> Scope: this is a **simulation** demonstrator. The camera-frame → body-frame
> mapping is an assumed, configurable convention (not a validated extrinsic
> calibration), and all velocities are clamped. The conversion math lives in
> `src/precision_landing/mavlink_offboard.py` and is unit-tested in
> `tests/test_mavlink_offboard.py`. Do not point this at real hardware without a
> proper extrinsic, estimator integration, and failsafes.

### Running the bridge on native Windows instead

If you'd rather keep the bridge on the Windows side (matching the OpenCV demo),
note that `127.0.0.1` will **not** reach SITL — WSL2 is a separate network
namespace. You'd need to either:

- point the bridge at the WSL2 IP (`ip addr show eth0` inside WSL gives it; it
  changes on reboot), and configure PX4's MAVLink instance to broadcast to the
  Windows host, or
- run [QGroundControl](https://docs.qgroundcontrol.com/) on Windows (see Step 5).

For development, running the bridge inside WSL is the path of least resistance.

## Step 5 — Connect QGroundControl (recommended)

QGC gives you a GUI to arm/takeoff and clears the `No connection to the GCS`
preflight check that otherwise blocks arming. Install QGC for Windows from
qgroundcontrol.com and run it while SITL is up.

By default SITL only sends MAVLink to `127.0.0.1` *inside* WSL (you'll see
`MAVLink only on localhost` in the startup log), so QGC on Windows can't see it.
`param set MAV_0_BROADCAST 1` at the `pxh>` prompt is **not** enough under
default WSL2 NAT networking. The fix that works is **mirrored networking**, which
makes WSL and Windows share `localhost`.

In PowerShell:

```powershell
@"
[wsl2]
networkingMode=mirrored
"@ | Out-File -FilePath "$env:USERPROFILE\.wslconfig" -Encoding ascii
wsl --shutdown
```

(Needs Windows 11 22H2 / build 22621+ — check with `winver`. Append the line to
an existing `.wslconfig` rather than overwriting if you already have one.)

Relaunch Ubuntu, restart SITL, and QGC auto-connects on UDP `14550` — no
broadcast param needed in mirrored mode. If it stays disconnected, allow QGC
through Windows Firewall (PowerShell as Admin):

```powershell
New-NetFirewallRule -DisplayName "QGC UDP 14550" -Direction Inbound -Protocol UDP -LocalPort 14550 -Action Allow
```

## Troubleshooting

- **`ninja: error: unknown target 'gz_x500'`** — leftover from an older/partial
  build. Clean and retry: `make distclean && make px4_sitl gz_x500`.
- **Gazebo window doesn't appear / OpenGL errors** — confirm you're on Windows
  11 with WSLg (`wsl --update` from PowerShell to refresh it). If GPU rendering
  fails, force software rendering: `LIBGL_ALWAYS_SOFTWARE=1 make px4_sitl gz_x500`,
  or just use `HEADLESS=1`.
- **Gazebo window opens but is blank/grey with `[WARN:COPY MODE]` in the title**
  — WSLg can't drive Gazebo's GPU renderer. The fix that worked: force Qt onto
  X11 and (if needed) software GL. You can attach a GUI client to an
  already-running SITL server without restarting PX4 — in a second terminal:
  `QT_QPA_PLATFORM=xcb gz sim -g` (add `LIBGL_ALWAYS_SOFTWARE=1` in front if
  still blank, and `--render-engine ogre` to drop to the lighter engine).
  Sanity-check the GL layer itself with `glxgears` (from `mesa-utils`); if that's
  also blank, update your Windows GPU driver, then `wsl --update` + `wsl --shutdown`.
- **Build is extremely slow or errors out** — you're probably building under
  `/mnt/c`. Move the checkout into the Linux filesystem (`~/dev`); the script
  already defaults there.
- **Out-of-memory during build** — cap/raise WSL memory via a `.wslconfig` file
  in your Windows user folder (`[wsl2]` / `memory=8GB`), then `wsl --shutdown`.
- **Submodule checkout fails midway** — re-run the script; it's idempotent, or
  inside the repo run `git submodule update --init --recursive`.

## References

- PX4 WSL2 dev environment: https://docs.px4.io/main/en/dev_setup/dev_env_windows_wsl
- PX4 Gazebo simulation: https://docs.px4.io/main/en/sim_gazebo_gz/
- PX4 v1.17.0 release: https://github.com/PX4/PX4-Autopilot/releases/tag/v1.17.0
- WSL install guide: https://learn.microsoft.com/en-us/windows/wsl/install
