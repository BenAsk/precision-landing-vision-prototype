from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription(
        [
            Node(package="precision_landing", executable="camera_node", name="camera_node"),
            Node(package="precision_landing", executable="fiducial_detector_node", name="fiducial_detector_node"),
            Node(package="precision_landing", executable="landing_controller_node", name="landing_controller_node"),
            Node(package="precision_landing", executable="logger_node", name="logger_node"),
        ]
    )

