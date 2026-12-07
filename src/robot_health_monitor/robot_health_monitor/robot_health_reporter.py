"""
Node 2: Robot Health Reporter (robot_health_reporter)
=====================================================

Visual Data Flow:

  +-------------------------+       Topic: /robot/health       +-------------------------+
  | Node 1:                 |  ----------------------------->  | Node 2:                 |
  | sensor_health_monitor   |  Type: RobotHealth (every 0.5 s) | robot_health_reporter   |
  +-------------------------+                                  +------------+------------+
                                                                            |
                                                                            v
                                                               +-------------------------+
                                                               | health_callback(msg)    |
                                                               | Logs formatted report   |
                                                               | to the terminal         |
                                                               +-------------------------+
"""

import rclpy
from rclpy.node import Node

from robot_health_interfaces.msg import RobotHealth


class RobotHealthReporter(Node):
    """Subscribes to /robot/health and prints live health reports to the console."""

    def __init__(self):
        # Register this node in the ROS 2 graph as 'robot_health_reporter'
        super().__init__('robot_health_reporter')

        # Subscribe to continuous health reports published by Node 1
        self.health_sub = self.create_subscription(
            RobotHealth,
            '/robot/health',
            self.health_callback,
            10,
        )

        self.get_logger().info('Robot Health Reporter Started!')

    def health_callback(self, msg):
        """Display each incoming RobotHealth message in a readable format."""
        self.get_logger().info(
            f'''
            ===== ROBOT HEALTH REPORT =====
            LiDAR       : {msg.lidar_healthy}
            IMU         : {msg.imu_healthy}
            Joint States: {msg.joint_states_healthy}
            Camera      : {msg.camera_healthy}
            Overall     : {msg.overall_healthy}
            Status      : {msg.status_message}
            ===============================
            '''
        )


def main(args=None):
    """Initialize ROS 2, spin the reporter node, and shut down cleanly."""
    rclpy.init(args=args)
    node = RobotHealthReporter()

    try:
        # Keep listening for incoming /robot/health messages
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        # Clean up node resources and shut down ROS 2
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
