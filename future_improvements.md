# Future Improvements and Known Gaps

This document lists the current limitations of the project and practical engineering improvements that can be added next. None of these items are claimed as already implemented in the current codebase.

## 1. Current Gaps Found in the Workspace

These are small items noticed during inspection of the current packages:

1. **No launch file in `robot_health_monitor`**:
   Currently, each node (`sensor_health_monitor`, `robot_health_reporter`, `robot_diagnostics`) must be started manually in a separate terminal. Adding a Python launch file (for example, `launch/health_monitor.launch.py`) would allow starting the monitoring stack with one `ros2 launch` command.
2. **Placeholder package metadata**:
   In `src/robot_health_monitor/package.xml` and `src/robot_health_monitor/setup.py`, `description`, `license`, and `maintainer_email` still contain `TODO` values from `ros2 pkg create`.
3. **Hardcoded timeout and timer period**:
   In `sensor_health_monitor.py`, `timeout = 2.0` and the timer interval `0.5` are hardcoded inside the code instead of being declared as ROS 2 parameters.
4. **Empty `header.frame_id`**:
   `sensor_health_monitor.py` stamps `self.latest_report.header.stamp` with ROS time, but leaves `header.frame_id` empty (`''`). Setting it to `'base_link'` or a configurable parameter makes the header more informative.
5. **Shutdown handling in `robot_diagnostics.py`**:
   `robot_diagnostics.py` calls `rclpy.spin(node)` without a `try/except KeyboardInterrupt` block, and stays running after printing its single diagnostic report instead of shutting down once the service response is handled.
6. **Mixed comment languages**:
   `sensor_health_monitor.py` uses English comments, while `robot_health_reporter.py` and `robot_diagnostics.py` contain Roman Urdu comments. Standardizing comments to English makes the code easier for international reviewers to read.

## 2. Engineering Improvements for a Real Robot

1. **ROS 2 Parameters for Configuration**:
   Use `declare_parameter()` for `timeout_sec`, `check_period_sec`, and sensor topic names so the same node works on different robots without editing Python code.
2. **Per-Sensor Timeout Thresholds**:
   Different sensors publish at different rates. For example, an IMU may publish at 100 Hz while a camera publishes at 15 Hz or a GPS at 1 Hz. Using per-sensor timeouts avoids false alarms and detects fast-sensor dropouts sooner.
3. **Specific Fault Messages**:
   Instead of a single generic message (`One or more sensors are unhealthy`), list the exact failing sensors in `status_message` (for example: `Unhealthy sensors: camera`).
4. **Data Validity Checks Beyond Arrival Time**:
   Checking arrival time only proves that messages are arriving. On a real robot, a sensor can still publish empty images, all-NaN LiDAR scans, or frozen IMU values. Future checks should inspect message content and publish frequency (Hz).
5. **Standard `diagnostic_msgs/msg/DiagnosticArray` Support**:
   ROS 2 provides standard diagnostic tools (`rqt_robot_monitor`, `diagnostic_aggregator`) that listen to `/diagnostics`. Publishing standard `DiagnosticArray` messages alongside `/robot/health` would integrate this system with standard ROS 2 tooling.
6. **Safety Action Integration**:
   Connect the health monitor to a safety supervisor node that stops robot motion (publishes zero velocity to `/cmd_vel` or triggers an emergency stop) when a critical sensor such as LiDAR fails.
7. **Automated Unit and Integration Tests**:
   Add `pytest` tests using mock publishers and ROS 2 launch testing to verify healthy reports, timeout transitions, and service responses automatically in CI.
