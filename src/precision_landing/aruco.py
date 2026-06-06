from __future__ import annotations

from dataclasses import dataclass


DEFAULT_DICTIONARY_NAME = "DICT_6X6_250"
DEFAULT_MARKER_ID = 23
DEFAULT_MARKER_LENGTH_M = 0.15


@dataclass(frozen=True)
class DetectionResult:
    corners: object
    ids: object
    rejected: object


def dictionary_constant(dictionary_name: str) -> int:
    import cv2

    if not hasattr(cv2.aruco, dictionary_name):
        raise ValueError(f"Unknown ArUco dictionary '{dictionary_name}'. Example: DICT_6X6_250")
    return getattr(cv2.aruco, dictionary_name)


def get_dictionary(dictionary_name: str = DEFAULT_DICTIONARY_NAME):
    import cv2

    return cv2.aruco.getPredefinedDictionary(dictionary_constant(dictionary_name))


def create_detector(dictionary_name: str = DEFAULT_DICTIONARY_NAME):
    import cv2

    dictionary = get_dictionary(dictionary_name)
    if hasattr(cv2.aruco, "ArucoDetector"):
        parameters = cv2.aruco.DetectorParameters()
        return cv2.aruco.ArucoDetector(dictionary, parameters)
    return dictionary


def detect_markers(frame, detector_or_dictionary) -> DetectionResult:
    import cv2

    if hasattr(detector_or_dictionary, "detectMarkers"):
        corners, ids, rejected = detector_or_dictionary.detectMarkers(frame)
    else:
        corners, ids, rejected = cv2.aruco.detectMarkers(frame, detector_or_dictionary)
    return DetectionResult(corners=corners, ids=ids, rejected=rejected)


def generate_marker_image(marker_id: int = DEFAULT_MARKER_ID, side_pixels: int = 1000, dictionary_name: str = DEFAULT_DICTIONARY_NAME):
    import cv2

    dictionary = get_dictionary(dictionary_name)
    if hasattr(cv2.aruco, "generateImageMarker"):
        return cv2.aruco.generateImageMarker(dictionary, marker_id, side_pixels)

    image = None
    image = cv2.aruco.drawMarker(dictionary, marker_id, side_pixels, image, 1)
    return image


def draw_detections(frame, corners, ids) -> None:
    import cv2

    if ids is not None and len(ids) > 0:
        cv2.aruco.drawDetectedMarkers(frame, corners, ids)


def first_matching_marker(corners, ids, marker_id: int | None = None):
    if ids is None or len(ids) == 0:
        return None, None
    flat_ids = ids.flatten()
    if marker_id is None:
        return corners[0], int(flat_ids[0])
    for index, detected_id in enumerate(flat_ids):
        if int(detected_id) == marker_id:
            return corners[index], int(detected_id)
    return None, None

