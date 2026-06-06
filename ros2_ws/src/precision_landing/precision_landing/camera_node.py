from __future__ import annotations


def main() -> None:
    import rclpy
    from rclpy.node import Node

    class CameraNode(Node):
        def __init__(self) -> None:
            super().__init__("camera_node")
            self.get_logger().info("camera_node scaffold: publish /camera/image_raw in the ROS layer.")

    rclpy.init()
    node = CameraNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

