from __future__ import annotations


def main() -> None:
    import rclpy
    from geometry_msgs.msg import Vector3Stamped
    from rclpy.node import Node
    from std_msgs.msg import String

    class LandingControllerNode(Node):
        def __init__(self) -> None:
            super().__init__("landing_controller_node")
            self.state_pub = self.create_publisher(String, "/landing_state", 10)
            self.command_pub = self.create_publisher(Vector3Stamped, "/landing_command", 10)
            self.get_logger().info("landing_controller_node scaffold: publish /landing_state and /landing_command.")

    rclpy.init()
    node = LandingControllerNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

