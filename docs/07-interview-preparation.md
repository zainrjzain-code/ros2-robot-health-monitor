# 07 - Interview Preparation

This guide prepares you to explain and defend this project clearly in a robotics engineering interview. Every answer stays 100% honest about what is implemented today and what would be added for a real robot.

---

## 1. Project Explanations by Time Limit

### 30-Second Explanation (Elevator Pitch)

> I built a ROS 2 Humble sensor health monitoring system for a simulated mobile robot. It watches four live sensor topics: LiDAR, IMU, wheel joint states, and camera. A monitor node tracks the last arrival time of each sensor and flags any sensor as unhealthy if it goes silent for more than 2 seconds. It publishes continuous health reports on a custom topic every 0.5 seconds and also provides a custom ROS 2 service so a diagnostic node can query the latest health snapshot on demand.

### 1-Minute Technical Explanation

> The project is split into two ROS 2 packages: `robot_health_interfaces`, an `ament_cmake` package that defines a custom `RobotHealth` message and `GetRobotHealth` service, and `robot_health_monitor`, an `ament_python` package with three nodes.
>
> Node 1 (`sensor_health_monitor`) subscribes to `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw` using `qos_profile_sensor_data`. Each callback records the arrival time using `time.monotonic()`. A 0.5-second timer checks whether each sensor is within a 2.0-second timeout, updates a `RobotHealth` object, publishes it to `/robot/health`, and keeps it in memory for the `/get_robot_health` service server.
>
> Node 2 (`robot_health_reporter`) subscribes to `/robot/health` for continuous terminal monitoring, and Node 3 (`robot_diagnostics`) acts as an asynchronous service client to fetch the latest report on demand. I tested both normal operation against a Gazebo mobile robot and fault detection by simulating a camera stream outage.

### 3-Minute Architecture Explanation

Walk the interviewer through four parts in order:

1. **Problem**: Autonomous robots rely on multiple independent sensor drivers. If a sensor stops publishing, navigation or perception may fail silently. We need a lightweight watchdog layer that detects stale streams fast.
2. **Package Split**: I separated `robot_health_interfaces` (`ament_cmake`) from `robot_health_monitor` (`ament_python`). ROS 2 interface generation uses `rosidl_default_generators` via CMake, and keeping interfaces separate lets other Python or C++ packages reuse `RobotHealth` and `GetRobotHealth` cleanly.
3. **Node 1 Design (Event-Driven + Timer Watchdog)**:
   - Four lightweight subscribers record `time.monotonic()` in `self.last_seen` when messages arrive. I used `time.monotonic()` instead of wall-clock time so OS clock adjustments cannot break timeout math.
   - I used `qos_profile_sensor_data` (`BEST_EFFORT`) on sensor subscribers because in ROS 2 DDS a `BEST_EFFORT` subscriber is compatible with both `RELIABLE` Gazebo publishers and `BEST_EFFORT` real sensor drivers.
   - A 0.5-second timer runs `check_sensor_health()` so silence is still detected even when a sensor callback stops firing. It checks `current_time - last_seen <= 2.0`, computes `overall_healthy = all([...])`, stamps `header.stamp` with the ROS clock, publishes to `/robot/health`, and stores `self.latest_report`.
4. **Two Consumption Patterns (Topic + Service)**:
   - Node 2 (`robot_health_reporter`) subscribes to `/robot/health` for continuous monitoring.
   - Node 3 (`robot_diagnostics`) calls `/get_robot_health` asynchronously (`call_async` + `add_done_callback`) for on-demand diagnostics.
   - Mention honest limitations: currently tested in Gazebo only, timeout is hardcoded at `2.0` s rather than a ROS 2 parameter, and there is no launch file in `robot_health_monitor` yet.

---

## 2. Core Design Questions and Answers

### Q1: Why did you use a Topic for continuous reporting AND a Service for on-demand diagnostics?
**Answer**:
- A **topic** (`/robot/health`) is best for continuous, one-to-many streaming. Dashboards, loggers, or a safety node can all subscribe and receive updates every 0.5 seconds without polling.
- A **service** (`/get_robot_health`) is best for request-response queries. When an operator or startup check runs `robot_diagnostics`, it only needs one snapshot right now, not a continuous stream.

### Q2: How does your system detect stale sensor data?
**Answer**:
Each sensor has a subscriber callback that stores `time.monotonic()` in a dictionary (`self.last_seen`). A periodic timer runs every `0.5` seconds and checks `current_time - last_time <= 2.0` for each sensor. If `last_time` is `None` (never received) or elapsed time exceeds `2.0` seconds, that sensor is marked `False`, and `overall_healthy` becomes `False`.

### Q3: Why do you need a Timer? Why not check sensor health inside the sensor callbacks?
**Answer**:
Because a subscriber callback only runs when a message arrives. If a sensor crashes and stops publishing, its callback will never be called again. A timer keeps firing every `0.5` seconds regardless of incoming messages, which is what allows the node to detect silence.

### Q4: Why did you use `time.monotonic()` instead of `time.time()` or `self.get_clock().now()`?
**Answer**:
`time.monotonic()` is a monotonic system clock that never jumps backward if NTP or the OS adjusts the clock, so `current_time - last_time` is always safe for timeout checks. Meanwhile, I used `self.get_clock().now().to_msg()` for `header.stamp` so the published ROS 2 message carries the proper ROS timestamp. (Note: if running purely with `use_sim_time:=true` and wanting timeouts to pause when Gazebo pauses, using `self.get_clock().now()` for timeouts too would be a good improvement.)

### Q5: What does QoS mean, and why did you use `qos_profile_sensor_data` on the sensor subscribers?
**Answer**:
QoS (Quality of Service) controls how DDS delivers messages, including reliability (`RELIABLE` vs `BEST_EFFORT`), history depth, and durability. High-rate sensors like cameras and LiDAR often publish with `BEST_EFFORT` to avoid retransmission delays. In ROS 2, a `BEST_EFFORT` subscriber can connect to both `BEST_EFFORT` and `RELIABLE` publishers (for example, Gazebo's `/scan` publisher is `RELIABLE`), whereas a `RELIABLE` subscriber would fail to connect to a `BEST_EFFORT` sensor driver.

### Q6: Why did you put `RobotHealth.msg` and `GetRobotHealth.srv` in a separate `ament_cmake` package?
**Answer**:
In ROS 2, `rosidl_default_generators` requires an `ament_cmake` package to build custom messages and services. Putting interfaces in `robot_health_interfaces` also decouples the data definitions from the Python implementation, so any future C++ or Python node can depend only on `robot_health_interfaces`.

### Q7: Why does `robot_diagnostics` use `call_async()` instead of a synchronous `call()`?
**Answer**:
In `rclpy`, synchronous service calls can deadlock if called inside callbacks or block the node's executor. Using `call_async(request)` with `future.add_done_callback(self.response_callback)` keeps the node non-blocking while `rclpy.spin(node)` processes the response.

---

## 3. Practical Debugging and Scenario Questions

### Q8: You start `sensor_health_monitor`, and `lidar_healthy` stays `False` even though `ros2 topic list` shows `/scan`. How do you debug it?
**Answer**:
1. Check if messages are actually being published: `ros2 topic hz /scan`.
2. Check message type and QoS compatibility: `ros2 topic info -v /scan` (make sure the topic type is `sensor_msgs/msg/LaserScan` and QoS matches).
3. Check `ros2 node info /sensor_health_monitor` to verify the subscription is on `/scan` and there is no namespace mismatch.
4. Check `ROS_DOMAIN_ID` in both terminals to make sure the publisher and subscriber are on the same domain.

### Q9: What happens if `robot_diagnostics` starts BEFORE `sensor_health_monitor`?
**Answer**:
`robot_diagnostics` has a `while not self.health_client.wait_for_service(timeout_sec=1.0):` loop. It logs `Waiting for Health Monitor Service...` every second until `sensor_health_monitor` starts and advertises `/get_robot_health`, then sends the request automatically.

### Q10: What happens if a sensor publishes garbage data (for example, all `NaN` values in LiDAR or a frozen black image from the camera)?
**Answer**:
Honestly, the current implementation will still mark that sensor as `True` because it only checks message freshness (arrival time), not data content. To catch corrupted or frozen data on a real robot, I would add basic payload validation in each callback (checking for empty arrays, `NaN`/infinite ratios, or unchanged frame timestamps) and publish rate checks.

### Q11: What are the current limitations of this project, and how would you improve it for a real robot?
**Answer**:
Current limitations:
1. Only checks arrival freshness with a single hardcoded `2.0` s timeout for all four sensors.
2. `status_message` says `'One or more sensors are unhealthy'` instead of naming which sensor failed.
3. No launch file in `robot_health_monitor` yet, and `robot_diagnostics` stays spinning after printing its one-time report.
4. Tested in Gazebo simulation only, not on physical hardware.

Next improvements for a real robot:
1. Move timeout, timer period, and topic names into ROS 2 parameters (`declare_parameter`) with per-sensor timeouts.
2. Add a Python launch file for the monitoring nodes.
3. Publish standard `diagnostic_msgs/msg/DiagnosticArray` on `/diagnostics` for compatibility with `rqt_robot_monitor`.
4. Connect `overall_healthy` to a safety supervisor that stops robot motion when critical sensors fail.
5. Add automated `pytest` and launch tests.
