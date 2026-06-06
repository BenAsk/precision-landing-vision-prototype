#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# setup_px4_sitl.sh
# Bootstrap PX4 SITL (Gazebo gz / x500) inside a WSL2 Ubuntu environment for
# the precision-landing vision prototype.
#
# Run this INSIDE WSL2 Ubuntu (not PowerShell). See docs/px4_sitl_setup.md.
#
# Usage:
#   bash setup_px4_sitl.sh           # clone + setup + build (default)
#   PX4_TAG=v1.16.2 bash setup_px4_sitl.sh   # pin a different stable tag
#   SKIP_BUILD=1 bash setup_px4_sitl.sh      # set up toolchain only
#
# The script is idempotent: re-running it re-uses an existing checkout.
# ---------------------------------------------------------------------------
set -euo pipefail

# --- Config ----------------------------------------------------------------
PX4_TAG="${PX4_TAG:-v1.17.0}"          # latest stable as of 2026-06; override via env
PX4_DIR="${PX4_DIR:-$HOME/dev/PX4-Autopilot}"
SIM_TARGET="${SIM_TARGET:-gz_x500}"    # Gazebo (gz) x500 quadcopter
SKIP_BUILD="${SKIP_BUILD:-0}"

log()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[warn]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[error]\033[0m %s\n' "$*" >&2; exit 1; }

# --- Sanity checks ---------------------------------------------------------
[[ "$(id -u)" -eq 0 ]] && die "Do not run as root. Run as your normal WSL user (the PX4 setup script needs a sudo-capable non-root user)."

if ! grep -qiE "(microsoft|wsl)" /proc/version 2>/dev/null; then
  warn "This does not look like WSL2. The script still works on plain Ubuntu, but the docs assume WSL2."
fi

if [[ "$PX4_DIR" == /mnt/c/* || "$PX4_DIR" == /mnt/[a-z]/* ]]; then
  warn "PX4_DIR is on a Windows drive (/mnt/...). Builds there are very slow and can fail."
  warn "Strongly prefer a path inside the Linux filesystem, e.g. \$HOME/dev/PX4-Autopilot."
fi

command -v git >/dev/null 2>&1 || { log "Installing git"; sudo apt-get update -y && sudo apt-get install -y git; }

# --- Ensure the OSRF Gazebo apt repo is present ----------------------------
# PX4's Tools/setup/ubuntu.sh installs gz-harmonic, but on a fresh Ubuntu the
# OSRF package repository is often missing, causing:
#   E: Unable to locate package gz-harmonic
# Add it up front so the toolchain install succeeds.
ensure_gazebo_repo() {
  if [[ -f /etc/apt/sources.list.d/gazebo-stable.list ]] && \
     [[ -f /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg ]]; then
    log "OSRF Gazebo apt repo already configured"
    return 0
  fi
  log "Adding OSRF Gazebo apt repository (provides gz-harmonic)"
  sudo apt-get update -y
  sudo apt-get install -y curl lsb-release gnupg
  sudo curl -fsSL https://packages.osrfoundation.org/gazebo.gpg \
    --output /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
    | sudo tee /etc/apt/sources.list.d/gazebo-stable.list > /dev/null
  sudo apt-get update -y
}
ensure_gazebo_repo

# --- Clone / update PX4 ----------------------------------------------------
if [[ -d "$PX4_DIR/.git" ]]; then
  log "PX4 checkout already exists at $PX4_DIR — fetching tags"
  git -C "$PX4_DIR" fetch --tags --depth 1 origin "refs/tags/$PX4_TAG:refs/tags/$PX4_TAG" || git -C "$PX4_DIR" fetch --tags
else
  log "Cloning PX4-Autopilot ($PX4_TAG) into $PX4_DIR"
  mkdir -p "$(dirname "$PX4_DIR")"
  git clone https://github.com/PX4/PX4-Autopilot.git "$PX4_DIR"
fi

log "Checking out $PX4_TAG and syncing submodules (this can take several minutes)"
git -C "$PX4_DIR" checkout "$PX4_TAG"
git -C "$PX4_DIR" submodule update --init --recursive

# --- Toolchain setup -------------------------------------------------------
# Tools/setup/ubuntu.sh installs the common build toolchain. By default it also
# installs the simulation stack (Gazebo). We pass no --no-sim-tools so Gazebo
# deps are included.
log "Running PX4 Ubuntu setup script (installs build + simulation toolchain)"
bash "$PX4_DIR/Tools/setup/ubuntu.sh"

# --- Build SITL ------------------------------------------------------------
if [[ "$SKIP_BUILD" == "1" ]]; then
  log "SKIP_BUILD=1 set — toolchain installed, skipping the px4_sitl build."
  echo "Build later with:  cd \"$PX4_DIR\" && make px4_sitl $SIM_TARGET"
else
  log "Building px4_sitl $SIM_TARGET (first build downloads Gazebo assets and can take 15-40 min)"
  ( cd "$PX4_DIR" && make px4_sitl "$SIM_TARGET" HEADLESS="${HEADLESS:-0}" ) || {
    warn "Build failed. A common fix after a partial/old build is a clean rebuild:"
    warn "    cd \"$PX4_DIR\" && make distclean && make px4_sitl $SIM_TARGET"
    die  "px4_sitl build did not complete."
  }
fi

# --- Done ------------------------------------------------------------------
log "Done."
cat <<EOF

PX4 SITL is set up at: $PX4_DIR  (tag $PX4_TAG)

Launch the simulator:
    cd "$PX4_DIR"
    make px4_sitl $SIM_TARGET            # with Gazebo GUI (needs WSLg / Windows 11)
    # or headless (no GUI, lighter):
    HEADLESS=1 make px4_sitl $SIM_TARGET

At the pxh> prompt, try:   commander takeoff     and    commander land

PX4 exposes a MAVLink offboard UDP link on 127.0.0.1:14540 inside WSL.
Connect the Valinor bridge (run it inside WSL, from the repo root):
    python src/mavlink_landing_bridge.py --connection udp:127.0.0.1:14540 --csv data/runs/<run>.csv

See docs/px4_sitl_setup.md for the full walkthrough and Windows<->WSL networking notes.
EOF
