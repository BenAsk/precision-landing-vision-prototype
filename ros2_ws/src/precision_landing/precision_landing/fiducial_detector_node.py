from __future__ import annotations


def main() -> None:
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from rclpy.node import Node

    class FiducialDetectorNode(Node):
        def __init__(self) -> None:
            super().__init__("fiducial_detector_node")
            self.publisher = self.create_publisher(PoseStamped, "/landing_target/pose", 10)
            self.get_logger().info("fiducial_detector_node scaffold: subscribe /camera/image_raw, publish /landing_target/pose.")

    rclpy.init()
    node = FiducialDetectorNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

