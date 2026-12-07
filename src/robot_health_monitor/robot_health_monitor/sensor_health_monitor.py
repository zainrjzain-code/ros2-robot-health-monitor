import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

# Standard ROS 2 sensor message types
from sensor_msgs.msg import LaserScan
from sensor_msgs.msg import Imu
from sensor_msgs.msg import JointState
from sensor_msgs.msg import Image

# Custom interfaces created in our workspace
from robot_health_interfaces.msg import RobotHealth
from robot_health_interfaces.srv import GetRobotHealth


class SensorHealthMonitor(Node):

    def __init__(self):
        # Initialize the parent ROS 2 Node
        # The node name in the ROS graph will be 'sensor_health_monitor'
        super().__init__('sensor_health_monitor')

        # -----------------------------------------
        # PATCH 1: INTERNAL MEMORY
        # -----------------------------------------

        # Timestamp of the last received message for each sensor
        # Initialized to None, indicating no data has been received yet
        self.last_seen = {
            'lidar': None,
            'imu': None,
            'joint_states': None,
            'camera': None
        }

        # Create a health report object
        # This report will be updated, published, and returned via service
        self.latest_report = RobotHealth()

        # -----------------------------------------
        # PATCH 2: SUBSCRIBERS
        # -----------------------------------------

        # Subscribe to LiDAR data on the /scan topic
        # Executes lidar_callback whenever new data arrives
        self.lidar_sub = self.create_subscription(
            LaserScan,
            '/scan',
            self.lidar_callback,
            qos_profile_sensor_data
        )

        # Subscribe to IMU data on the /imu/data topic
        self.imu_sub = self.create_subscription(
            Imu,
            '/imu/data',
            self.imu_callback,
            qos_profile_sensor_data
        )

        # Subscribe to robot joint state information
        self.joint_sub = self.create_subscription(
            JointState,
            '/joint_states',
            self.joint_callback,
            qos_profile_sensor_data
        )

        # Subscribe to the camera image stream
        self.camera_sub = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.camera_callback,
            qos_profile_sensor_data
        )

        # -----------------------------------------
        # PATCH 3: PUBLISHER
        # -----------------------------------------

        # Publish the custom RobotHealth report
        # Topic name is /robot/health
        self.health_pub = self.create_publisher(
            RobotHealth,
            '/robot/health',
            10
        )

        # -----------------------------------------
        # PATCH 4: SERVICE SERVER
        # -----------------------------------------

        # Executes handle_health_request when a client calls /get_robot_health
        self.health_service = self.create_service(
            GetRobotHealth,
            '/get_robot_health',
            self.handle_health_request
        )

        # -----------------------------------------
        # PATCH 5: TIMER
        # -----------------------------------------

        # Run the health check function every 0.5 seconds
        self.timer = self.create_timer(
            0.5,
            self.check_sensor_health
        )

        self.get_logger().info(
            'Sensor Health Monitor Started!'
        )

    # =========================================
    # PATCH 6: SENSOR CALLBACK FUNCTIONS
    # =========================================

    # Record the arrival timestamp when a LiDAR message is received
    def lidar_callback(self, msg):
        self.last_seen['lidar'] = time.monotonic()

    # Record the arrival timestamp when an IMU message is received
    def imu_callback(self, msg):
        self.last_seen['imu'] = time.monotonic()

    # Record the arrival timestamp when a JointState message is received
    def joint_callback(self, msg):
        self.last_seen['joint_states'] = time.monotonic()

    # Record the arrival timestamp when a Camera image is received
    def camera_callback(self, msg):
        self.last_seen['camera'] = time.monotonic()

    # =========================================
    # PATCH 7: SENSOR HEALTH CHECK FUNCTION
    # =========================================

    def is_sensor_healthy(self, sensor_name, current_time, timeout):

        # Retrieve the last received timestamp for this sensor
        last_time = self.last_seen[sensor_name]

        # If no data has been received yet, mark the sensor as unhealthy
        if last_time is None:
            return False

        # Calculate elapsed time since the last received message
        elapsed_time = current_time - last_time

        # Return True if elapsed time is within the timeout threshold, else False
        return elapsed_time <= timeout

    # =========================================
    # PATCH 8: COMPLETE HEALTH MONITORING
    # =========================================

    def check_sensor_health(self):

        # Get the current monotonic clock time
        current_time = time.monotonic()

        # Mark a sensor unhealthy if no data arrives within 2.0 seconds
        timeout = 2.0

        # Check the health status of all four sensors
        # Store the boolean results in the health report

        self.latest_report.lidar_healthy = (
            self.is_sensor_healthy('lidar', current_time, timeout)
        )

        self.latest_report.imu_healthy = (
            self.is_sensor_healthy('imu', current_time, timeout)
        )

        self.latest_report.joint_states_healthy = (
            self.is_sensor_healthy('joint_states', current_time, timeout)
        )

        self.latest_report.camera_healthy = (
            self.is_sensor_healthy('camera', current_time, timeout)
        )

        # all() returns True only if all four sensor statuses are True
        self.latest_report.overall_healthy = all([
            self.latest_report.lidar_healthy,
            self.latest_report.imu_healthy,
            self.latest_report.joint_states_healthy,
            self.latest_report.camera_healthy
        ])

        # Set a human-readable status message based on overall health
        if self.latest_report.overall_healthy:
            self.latest_report.status_message = 'All sensors are healthy'
        else:
            self.latest_report.status_message = 'One or more sensors are unhealthy'

        # Stamp the report header with the current ROS time
        self.latest_report.header.stamp = (
            self.get_clock().now().to_msg()
        )

        # Publish the complete health report to the topic
        self.health_pub.publish(self.latest_report)

    # =========================================
    # PATCH 9: SERVICE CALLBACK
    # =========================================

    def handle_health_request(self, request, response):

        # Copy the latest stored health report into the service response
        response.report = self.latest_report

        self.get_logger().info(
            'Health report requested by a client'
        )

        # Send the response back to the client
        return response


# =============================================
# PATCH 10: MAIN FUNCTION
# =============================================

def main(args=None):

    # Initialize ROS 2 communication
    rclpy.init(args=args)

    # Instantiate our SensorHealthMonitor node
    node = SensorHealthMonitor()

    try:
        # Keep the node alive and process callbacks
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        # Cleanly destroy the node
        node.destroy_node()

        # Shut down ROS 2 communication
        rclpy.shutdown()


# Entry point of the script
if __name__ == '__main__':
    main()