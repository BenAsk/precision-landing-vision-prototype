# WSL2 Setup

WSL2 is for the later ROS 2 and PX4 layers. It is not required for the first OpenCV webcam demo because native Windows Python is more reliable for direct USB webcam access.

Official reference: https://learn.microsoft.com/en-us/windows/wsl/install

Open PowerShell as Administrator:

```powershell
wsl --install
```

Restart when prompted. After restart, create the Ubuntu username and password.

Check WSL version:

```powershell
wsl --list --verbose
```

If needed:

```powershell
wsl --set-default-version 2
wsl --set-version Ubuntu 2
```

Update Ubuntu:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git curl wget build-essential python3-pip python3-venv
```

For ROS and PX4 work, keep files inside the WSL filesystem:

```bash
mkdir -p ~/dev
cd ~/dev
git clone <repo-url> precision-landing-vision-prototype
```

Avoid putting heavy ROS/PX4 build trees under `/mnt/c`.

