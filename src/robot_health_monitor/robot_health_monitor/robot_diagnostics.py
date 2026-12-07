
import rclpy
from rclpy.node import Node

from robot_health_interfaces.srv import GetRobotHealth


class RobotDiagnostics(Node):

    def __init__(self):
        super().__init__('robot_diagnostics')

        # Node 1 ki service se connect hone ke liye client banaya
        self.health_client = self.create_client(
            GetRobotHealth,
            '/get_robot_health'
        )

        self.get_logger().info('Robot Diagnostics Started!')

    def request_health(self):

        # Jab tak Node 1 ki service available nahi hoti wait karenge
        while not self.health_client.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Waiting for Health Monitor Service...')

        # Service request object banaya
        request = GetRobotHealth.Request()

        # Request bheji aur response ka wait asynchronous tareeqe se hoga
        future = self.health_client.call_async(request)

        # Jab response aa jayega to callback execute hoga
        future.add_done_callback(self.response_callback)

    def response_callback(self, future):

        try:
            response = future.result()

            # Node 1 se received report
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

    rclpy.init(args=args)

    node = RobotDiagnostics()

    node.request_health()

    rclpy.spin(node)

    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
