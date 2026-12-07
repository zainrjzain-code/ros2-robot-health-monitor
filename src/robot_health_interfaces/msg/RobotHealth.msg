# Custom Message: RobotHealth
# ===========================
#
# Visual Flow:
#   sensor_health_monitor ---> [/robot/health] ---> robot_health_reporter
#                         ---> [/get_robot_health response] ---> robot_diagnostics

# Standard ROS 2 header containing timestamp (stamp) and coordinate frame (frame_id)
std_msgs/Header header

# Individual sensor freshness flags (True = data received within 2.0 seconds)
bool lidar_healthy
bool imu_healthy
bool joint_states_healthy
bool camera_healthy

# Overall robot health (True only if all four sensors above are True)
bool overall_healthy

# Human-readable summary of the current robot health state
string status_message
