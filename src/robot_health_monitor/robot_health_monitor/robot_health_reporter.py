
import rclpy
from rclpy.node import Node

from robot_health_interfaces.msg import RobotHealth


class RobotHealthReporter(Node):

    def __init__(self):
        super().__init__('robot_health_reporter')

        # Node 1 ki health report receive karne ke liye subscriber
        self.health_sub = self.create_subscription(
            RobotHealth,
            '/robot/health',
            self.health_callback,
            10
        )

        self.get_logger().info('Robot Health Reporter Started!')

    # Jab bhi /robot/health par message ayega, ye callback chalega
    def health_callback(self, msg):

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
    rclpy.init(args=args)

    node = RobotHealthReporter()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
