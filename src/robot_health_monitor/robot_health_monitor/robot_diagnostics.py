"""
Node 3: Robot Diagnostics (robot_diagnostics)
=============================================

Visual Data Flow:

  +-------------------------+   1. Request: /get_robot_health   +-------------------------+
  | Node 3:                 |  -------------------------------> | Node 1:                 |
  | robot_diagnostics       |  Type: GetRobotHealth (empty req) | sensor_health_monitor   |
  | (Service Client)        |  <------------------------------- | (Service Server)        |
  +------------+------------+   2. Response: RobotHealth report +-------------------------+
               |
               v
  +-------------------------+
  | response_callback()     |
  | Prints HEALTHY/UNHEALTHY|
  | diagnostic summary      |
  +-------------------------+
"""

import rclpy
from rclpy.node import Node

from robot_health_interfaces.srv import GetRobotHealth


class RobotDiagnostics(Node):
    """Requests the latest RobotHealth report on demand via /get_robot_health."""

    def __init__(self):
        # Register this node in the ROS 2 graph as 'robot_diagnostics'
        super().__init__('robot_diagnostics')

        # Create a service client to connect to Node 1's health service
        self.health_client = self.create_client(
            GetRobotHealth,
            '/get_robot_health',
        )

        self.get_logger().info('Robot Diagnostics Started!')

    def request_health(self):
        """Wait for the health service and send an asynchronous health request."""
        # Wait until Node 1 advertises /get_robot_health
        while not self.health_client.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Waiting for Health Monitor Service...')

        # Build an empty service request
        request = GetRobotHealth.Request()

        # Send the request asynchronously so the ROS 2 executor does not block
        future = self.health_client.call_async(request)

        # Register response_callback to run automatically when the reply arrives
        future.add_done_callback(self.response_callback)

    def response_callback(self, future):
        """Read the service response and print a formatted diagnostic summary."""
        try:
            response = future.result()
            report = response.report

            self.get_logger().info('========== ROBOT DIAGNOSTICS ==========')
            self.get_logger().info(
                f'LiDAR        : {"HEALTHY" if report.lidar_healthy else "UNHEALTHY"}'
            )
            self.get_logger().info(
                f'IMU          : {"HEALTHY" if report.imu_healthy else "UNHEALTHY"}'
            )
            self.get_logger().info(
                f'Joint States : {"HEALTHY" if report.joint_states_healthy else "UNHEALTHY"}'
            )
            self.get_logger().info(
                f'Camera       : {"HEALTHY" if report.camera_healthy else "UNHEALTHY"}'
            )
            self.get_logger().info(
                f'Overall      : {"ROBOT HEALTHY" if report.overall_healthy else "ROBOT UNHEALTHY"}'
            )
            self.get_logger().info(
                f'Diagnostic   : {report.status_message}'
            )
            self.get_logger().info('======================================')

        except Exception as error:
            self.get_logger().error(f'Service call failed: {error}')


def main(args=None):
    """Initialize ROS 2, request one diagnostic report, and shut down cleanly."""
    rclpy.init(args=args)
    node = RobotDiagnostics()

    # Send the on-demand health request
    node.request_health()

    try:
        # Spin so the asynchronous service response callback can execute
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        # Clean up node resources and shut down ROS 2
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
