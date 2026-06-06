from __future__ import annotations


def put_lines(frame, lines: list[str], origin: tuple[int, int] = (16, 28), line_height: int = 24) -> None:
    import cv2

    x, y = origin
    for index, text in enumerate(lines):
        yy = y + index * line_height
        cv2.putText(frame, text, (x, yy), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(frame, text, (x, yy), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 1, cv2.LINE_AA)


def draw_axis(frame, camera_matrix, dist_coeffs, rvec, tvec, axis_length_m: float = 0.05) -> None:
    import cv2

    cv2.drawFrameAxes(frame, camera_matrix, dist_coeffs, rvec, tvec, axis_length_m)

