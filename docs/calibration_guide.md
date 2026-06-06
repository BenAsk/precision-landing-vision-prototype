# Camera Calibration Guide

The detector works without calibration, but centimeter pose estimates require camera intrinsics.

## Print Or Display A Chessboard

Generate a printable board that matches the calibration defaults (`9 x 6` internal corners, `0.024 m` squares):

```powershell
python src\03_generate_chessboard.py
```

Print `calibration/chessboard_9x6_24mm.png` at 100% scale on a flat, rigid sheet. If you use a different board, pass the actual values to the calibrate command:

```powershell
python src\06_calibrate_camera.py --columns 9 --rows 6 --square-size-m 0.024
```

## Capture Images

```powershell
python src\05_capture_calibration_images.py
```

Press space to save images. Capture:

- at least 10 usable images
- chessboard near the center and near image edges
- several rotations and distances
- sharp, evenly lit frames

## Calibrate

```powershell
python src\06_calibrate_camera.py
```

Outputs:

```text
calibration/output/camera_matrix.npy
calibration/output/dist_coeffs.npy
calibration/output/calibration_report.json
```

If calibration fails, delete blurry or partial chessboard images and capture more views.

