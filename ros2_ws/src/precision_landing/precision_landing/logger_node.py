from __future__ import annotations


def main() -> None:
    import rclpy
    from rclpy.node import Node

    class LoggerNode(Node):
        def __init__(self) -> None:
            super().__init__("logger_node")
            self.get_logger().info("logger_node scaffold: subscribe landing topics and write ROS-side logs.")

    rclpy.init()
    node = LoggerNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

