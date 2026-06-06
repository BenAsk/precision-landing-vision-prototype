# Raspberry Pi Port

Goal: later embedded Linux companion-computer credibility.

## Setup Sketch

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv python3-pip git
git clone <repo-url> precision-landing-vision-prototype
cd precision-landing-vision-prototype
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

USB camera test:

```bash
python src/01_camera_test.py --camera-index 0 --width 640 --height 480
```

## Performance Logging

Track:

- FPS from the overlay and CSV logs
- CPU load with `top` or `htop`
- RAM usage
- temperature with `vcgencmd measure_temp` when available

Start at `640 x 480` for reliability, then raise resolution only if FPS and latency are acceptable.

