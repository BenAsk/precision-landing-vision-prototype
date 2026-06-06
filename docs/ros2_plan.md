# ROS 2 Plan

Goal: add robotics architecture after the standalone OpenCV demo works.

Official ROS 2 Jazzy Ubuntu deb reference:

https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html

The ROS 2 Jazzy docs target Ubuntu Noble 24.04. Follow the official apt repository instructions exactly instead of copying stale key commands from this repo.

## Proposed Topics

```text
/camera/image_raw                 sensor_msgs/msg/Image
/landing_target/pose              geometry_msgs/msg/PoseStamped
/landing_state                    std_msgs/msg/String
/landing_command                  geometry_msgs/msg/Vector3Stamped
```

## Proposed Nodes

```text
camera_node
fiducial_detector_node
landing_controller_node
logger_node
```

## Acceptance Test

```bash
cd ros2_ws
colcon build
source install/setup.bash
ros2 launch precision_landing precision_landing.launch.py
ros2 topic list
ros2 topic echo /landing_target/pose
ros2 topic echo /landing_command
```

The current scaffold is intentionally minimal. It provides node names and topic placeholders without blocking the native OpenCV milestone.

