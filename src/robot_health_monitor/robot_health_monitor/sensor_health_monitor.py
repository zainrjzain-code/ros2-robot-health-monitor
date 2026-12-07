"""
Node 1: Sensor Health Monitor (sensor_health_monitor)
=====================================================

Visual Data Flow:

  Simulated Robot Sensors (Gazebo)
  +------------------------------+
  | /scan            (LaserScan) |---+
  | /imu/data        (Imu)       |---+   QoS: qos_profile_sensor_data
  | /joint_states    (JointState)|---+-------------------------------+
  | /camera/image_raw (Image)    |---+                               |
  +------------------------------+                                   v
                                                  +----------------------------------+
                                                  |      sensor_health_monitor       |
                                                  |                                  |
                                                  | 1. Callbacks save arrival time:  |
                                                  |    self.last_seen[sensor]        |
                                                  |                                  |
                                                  | 2. Timer runs every 0.5 seconds: |
                                                  |    checks elapsed <= 2.0 seconds |
                                                  |                                  |
                                                  | 3. Updates self.latest_report    |
                                                  +----------------+-----------------+
                                                                   |
                          +----------------------------------------+----------------------------------+
                          | (Topic: every 0.5 s)                                                      | (Service: on demand)
                          v                                                                           v
          +-------------------------------+                                           +-------------------------------+
          | /robot/health (RobotHealth)   |                                           | /get_robot_health             |
          | -> Node 2: reporter           |                                           | <- Node 3: robot_diagnostics  |
          +-------------------------------+                                           +-------------------------------+
"""

import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

# Standard ROS 2 sensor message types
from sensor_msgs.msg import Image
from sensor_msgs.msg import Imu
from sensor_msgs.msg import JointState
from sensor_msgs.msg import LaserScan

# Custom message and service defined in robot_health_interfaces
from robot_health_interfaces.msg import RobotHealth
from robot_health_interfaces.srv import GetRobotHealth


class SensorHealthMonitor(Node):
    """Monitors four robot sensors and reports whether their data is fresh."""

    def __init__(self):
        # Register this node in the ROS 2 graph as 'sensor_health_monitor'
        super().__init__('sensor_health_monitor')

        # ---------------------------------------------------------------------
        # 1. INTERNAL STATE
        # ---------------------------------------------------------------------

        # Store the last arrival time (monotonic seconds) for each sensor.
        # None means no message has been received from that sensor yet.
        self.last_seen = {
            'lidar': None,
            'imu': None,
            'joint_states': None,
            'camera': None,
        }

        # Store the latest health report so both the topic publisher and
        # the service server always share the same up-to-date status.
        self.latest_report = RobotHealth()

        # ---------------------------------------------------------------------
        # 2. SENSOR SUBSCRIBERS
        # ---------------------------------------------------------------------
        # qos_profile_sensor_data uses BEST_EFFORT reliability, which connects
        # cleanly to both BEST_EFFORT hardware drivers and RELIABLE Gazebo plugins.

        # Listen to LiDAR scans on /scan
        self.lidar_sub = self.create_subscription(
            LaserScan,
            '/scan',
            self.lidar_callback,
            qos_profile_sensor_data,
        )

        # Listen to IMU readings on /imu/data
        self.imu_sub = self.create_subscription(
            Imu,
            '/imu/data',
            self.imu_callback,
            qos_profile_sensor_data,
        )

        # Listen to wheel/joint states on /joint_states
        self.joint_sub = self.create_subscription(
            JointState,
            '/joint_states',
            self.joint_callback,
            qos_profile_sensor_data,
        )

        # Listen to camera images on /camera/image_raw
        self.camera_sub = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.camera_callback,
            qos_profile_sensor_data,
        )

        # ---------------------------------------------------------------------
        # 3. HEALTH REPORT PUBLISHER
        # ---------------------------------------------------------------------

        # Publish RobotHealth updates continuously on /robot/health
        self.health_pub = self.create_publisher(
            RobotHealth,
            '/robot/health',
            10,
        )

        # ---------------------------------------------------------------------
        # 4. ON-DEMAND HEALTH SERVICE SERVER
        # ---------------------------------------------------------------------

        # Return the latest RobotHealth report whenever a client calls /get_robot_health
        self.health_service = self.create_service(
            GetRobotHealth,
            '/get_robot_health',
            self.handle_health_request,
        )

        # ---------------------------------------------------------------------
        # 5. PERIODIC HEALTH CHECK TIMER
        # ---------------------------------------------------------------------

        # Run check_sensor_health() every 0.5 seconds (2 Hz).
        # A timer is needed so silent sensors are still detected when callbacks stop.
        self.timer = self.create_timer(
            0.5,
            self.check_sensor_health,
        )

        self.get_logger().info('Sensor Health Monitor Started!')

    # =========================================================================
    # 6. SENSOR CALLBACKS
    # =========================================================================
    # Each callback stays short and only records the arrival time using
    # time.monotonic(), which never jumps backward if the system clock changes.

    def lidar_callback(self, msg):
        """Record the arrival time of the latest LiDAR scan."""
        self.last_seen['lidar'] = time.monotonic()

    def imu_callback(self, msg):
        """Record the arrival time of the latest IMU message."""
        self.last_seen['imu'] = time.monotonic()

    def joint_callback(self, msg):
        """Record the arrival time of the latest JointState message."""
        self.last_seen['joint_states'] = time.monotonic()

    def camera_callback(self, msg):
        """Record the arrival time of the latest Camera image."""
        self.last_seen['camera'] = time.monotonic()

    # =========================================================================
    # 7. FRESHNESS CHECK HELPER
    # =========================================================================

    def is_sensor_healthy(self, sensor_name, current_time, timeout):
        """Return True if the sensor sent data within the timeout window."""
        last_time = self.last_seen[sensor_name]

        # If no message has ever arrived, mark the sensor unhealthy
        if last_time is None:
            return False

        # Calculate how many seconds have passed since the last message
        elapsed_time = current_time - last_time

        # Healthy if the last message arrived within the allowed timeout
        return elapsed_time <= timeout

    # =========================================================================
    # 8. PERIODIC HEALTH EVALUATION AND PUBLISHING
    # =========================================================================

    def check_sensor_health(self):
        """Evaluate all four sensors, update latest_report, and publish it."""
        # Take one clock reading so every sensor is checked at the same instant
        current_time = time.monotonic()

        # Maximum allowed silence (in seconds) before marking a sensor unhealthy
        timeout = 2.0

        # Check each sensor individually
        self.latest_report.lidar_healthy = self.is_sensor_healthy(
            'lidar', current_time, timeout
        )
        self.latest_report.imu_healthy = self.is_sensor_healthy(
            'imu', current_time, timeout
        )
        self.latest_report.joint_states_healthy = self.is_sensor_healthy(
            'joint_states', current_time, timeout
        )
        self.latest_report.camera_healthy = self.is_sensor_healthy(
            'camera', current_time, timeout
        )

        # The robot is healthy overall only when every monitored sensor is healthy
        self.latest_report.overall_healthy = all([
            self.latest_report.lidar_healthy,
            self.latest_report.imu_healthy,
            self.latest_report.joint_states_healthy,
            self.latest_report.camera_healthy,
        ])

        # Set a clear human-readable summary message
        if self.latest_report.overall_healthy:
            self.latest_report.status_message = 'All sensors are healthy'
        else:
            self.latest_report.status_message = 'One or more sensors are unhealthy'

        # Stamp the message header with the current ROS 2 clock time
        self.latest_report.header.stamp = self.get_clock().now().to_msg()

        # Publish the updated health report to /robot/health
        self.health_pub.publish(self.latest_report)

    # =========================================================================
    # 9. SERVICE REQUEST HANDLER
    # =========================================================================

    def handle_health_request(self, request, response):
        """Return the latest stored RobotHealth report to a service client."""
        response.report = self.latest_report
        self.get_logger().info('Health report requested by a client')
        return response


# =============================================================================
# 10. MAIN ENTRY POINT
# =============================================================================

def main(args=None):
    """Initialize ROS 2, spin the monitor node, and shut down cleanly."""
    rclpy.init(args=args)
    node = SensorHealthMonitor()

    try:
        # Keep the node alive so subscribers, timers, and services run
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        # Clean up node resources and shut down ROS 2
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
