from __future__ import annotations

import argparse
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plot landing telemetry from a run CSV.")
    parser.add_argument("csv_path", type=Path, help="Path to data/runs/*.csv")
    parser.add_argument("--output", type=Path, default=None, help="Output PNG path. Default: data/plots/<csv_stem>.png")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        import matplotlib.pyplot as plt
        import pandas as pd
    except ModuleNotFoundError:
        print("ERROR: pandas/matplotlib are not installed. Run: pip install -r requirements.txt")
        return 1
    if not args.csv_path.exists():
        print(f"ERROR: CSV not found: {args.csv_path}")
        return 1

    df = pd.read_csv(args.csv_path)
    output = args.output or Path("data/plots") / f"{args.csv_path.stem}.png"
    output.parent.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    axes[0].plot(df["elapsed_s"], df["x_error_cm"], label="x error cm")
    axes[0].plot(df["elapsed_s"], df["y_error_cm"], label="y error cm")
    axes[0].set_ylabel("Lateral cm")
    axes[0].legend()
    axes[0].grid(True)

    axes[1].plot(df["elapsed_s"], df["z_cm"], label="z cm", color="tab:green")
    axes[1].set_ylabel("Height cm")
    axes[1].legend()
    axes[1].grid(True)

    axes[2].plot(df["elapsed_s"], df["command_x_cm"], label="cmd x")
    axes[2].plot(df["elapsed_s"], df["command_y_cm"], label="cmd y")
    axes[2].plot(df["elapsed_s"], df["command_z_cm"], label="cmd z")
    axes[2].set_xlabel("Elapsed seconds")
    axes[2].set_ylabel("Command cm")
    axes[2].legend()
    axes[2].grid(True)

    fig.suptitle(args.csv_path.name)
    fig.tight_layout()
    fig.savefig(output, dpi=160)
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
