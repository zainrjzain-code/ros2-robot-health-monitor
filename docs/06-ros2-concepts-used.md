# 06 - ROS 2 Concepts Used (and Self-Check Exercises)

This guide explains every ROS 2 concept used in this project and shows exactly where it appears in the code. At the end, try the self-check exercises to test your understanding.

---

## Part 1: ROS 2 Concepts in This Project

### 1. ROS 2 Workspace
A workspace is a folder (here `~/ros2_ws`) that holds your `src/` packages along with generated `build/`, `install/`, and `log/` folders. You run `colcon build` from the workspace root.

### 2. ROS 2 Package
A package is the basic unit of software in ROS 2. This project has two packages:
- `robot_health_interfaces` (`ament_cmake` package for `.msg` and `.srv` files).
- `robot_health_monitor` (`ament_python` package for the three Python nodes).

### 3. Python Package (`ament_python`)
`robot_health_monitor` is an `ament_python` package. Its Python modules live in `robot_health_monitor/robot_health_monitor/` and are registered as runnable commands in `setup.py`.

### 4. Node
A node is an independent running program with one clear job. This project has three nodes:
- `sensor_health_monitor` (monitors sensors, publishes health, serves requests)
- `robot_health_reporter` (prints continuous health reports)
- `robot_diagnostics` (requests the latest report on demand)

### 5. Topic
A topic is a named channel for continuous, one-way message streams.
- Input sensor topics: `/scan`, `/imu/data`, `/joint_states`, `/camera/image_raw`
- Output health topic: `/robot/health`

### 6. Publisher
A publisher sends messages onto a topic.
- In `sensor_health_monitor.py`, `self.health_pub = self.create_publisher(RobotHealth, '/robot/health', 10)` publishes health reports every 0.5 seconds.

### 7. Subscriber
A subscriber listens to a topic and runs a callback whenever a message arrives.
- `sensor_health_monitor.py` has four subscribers (`lidar_sub`, `imu_sub`, `joint_sub`, `camera_sub`).
- `robot_health_reporter.py` has one subscriber (`health_sub`) on `/robot/health`.

### 8. Callback
A callback is a function that ROS 2 executes automatically when an event happens:
- Message arrives -> `lidar_callback`, `imu_callback`, `joint_callback`, `camera_callback`, `health_callback`
- Timer ticks -> `check_sensor_health`
- Service request arrives -> `handle_health_request`
- Async service response arrives -> `response_callback`

### 9. Timer
A timer runs a callback at a fixed time interval.
- In `sensor_health_monitor.py`, `self.create_timer(0.5, self.check_sensor_health)` runs every 0.5 seconds. This is essential because if a sensor stops publishing, its subscriber callback stops running, so only the timer can detect that more than 2.0 seconds have passed.

### 10. Custom Message (`.msg`)
A `.msg` file defines a structured data format for topics.
- `robot_health_interfaces/msg/RobotHealth.msg` bundles `header`, four boolean flags, `overall_healthy`, and `status_message` into one clean message.

### 11. Service, Service Server, Service Client, Request and Response
A service is a two-way, on-demand call (like asking a question and waiting for an answer).
- **Service definition**: `robot_health_interfaces/srv/GetRobotHealth.srv` has an empty **Request** and a **Response** containing `RobotHealth report`.
- **Service Server**: `sensor_health_monitor.py` creates `/get_robot_health` using `create_service(...)`.
- **Service Client**: `robot_diagnostics.py` connects to `/get_robot_health` using `create_client(...)` and sends an async request with `call_async(request)`.

### 12. QoS (Quality of Service)
QoS controls how ROS 2 delivers messages (reliability, history depth, durability).
- Sensor subscribers in `sensor_health_monitor.py` use `qos_profile_sensor_data` (`BEST_EFFORT` reliability).
- In this simulation, `gazebo_ros_lidar` publishes `/scan` as `RELIABLE`, while `sensor_health_monitor` subscribes as `BEST_EFFORT`. In ROS 2 DDS rules, a `RELIABLE` publisher is compatible with a `BEST_EFFORT` subscriber, so it works with both Gazebo plugins and `BEST_EFFORT` real-robot sensors.
- `/robot/health` uses depth `10` with default `RELIABLE` QoS so health reports are not dropped between Node 1 and Node 2.

### 13. Build System (`colcon`)
`colcon` builds all packages in `src/` in dependency order. Because `robot_health_monitor/package.xml` lists `<depend>robot_health_interfaces</depend>`, `colcon` builds `robot_health_interfaces` first.

### 14. `package.xml`
Describes a package's name, version, maintainer, license, build type (`ament_cmake` or `ament_python`), and dependencies (`rclpy`, `sensor_msgs`, `robot_health_interfaces`).

### 15. `setup.py`
Used by `ament_python` packages (`robot_health_monitor`) to install Python files and define `console_scripts` entry points (`sensor_health_monitor`, `robot_health_reporter`, `robot_diagnostics`).

### 16. `CMakeLists.txt`
Used by `ament_cmake` packages (`robot_health_interfaces`) to invoke `rosidl_generate_interfaces(...)` and compile `.msg` and `.srv` files into Python and C++ code.

### 17. Launch File
A Python script that starts multiple nodes at once.
- In this workspace, `my_mobile_robot/launch/sim.launch.py` starts Gazebo, `robot_state_publisher`, and spawns the robot.
- `robot_health_monitor` does not yet have its own launch file (listed as a planned improvement in `future_improvements.md`).

---

## Part 2: Learning Exercises

Try answering these without looking back at the code or diagrams first.

1. **Explain the data flow**: Starting from the simulated robot, trace how sensor data reaches both Node 2 and Node 3.
2. **Node 2 design**: Why does `robot_health_reporter` (Node 2) NOT need a publisher?
3. **Node 3 design**: How does `robot_diagnostics` (Node 3) get the latest health report? Does it subscribe to `/robot/health`?
4. **Predict a failure**: Suppose the simulated robot is healthy, and then the camera stops publishing on `/camera/image_raw`. What exact values will appear in `RobotHealth` after 2.5 seconds?
5. **Modify the timeout**: What would happen if you changed `timeout = 2.0` to `timeout = 0.05` in `sensor_health_monitor.py`? What if you changed it to `timeout = 30.0`?
6. **Add a fifth sensor**: If you wanted to monitor a GPS topic `/gps/fix` (`sensor_msgs/msg/NavSatFix`), which files would you need to update?
7. **Topic vs Service**: Using this project as an example, explain why `/robot/health` is a topic while `/get_robot_health` is a service.

---

## Part 3: Self-Check Answers

1. **Data flow**: Gazebo publishes `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw`. Node 1's four callbacks save `time.monotonic()` in `self.last_seen`. Every 0.5 seconds, Node 1's timer runs `check_sensor_health()`, checks `current_time - last_seen <= 2.0`, updates `self.latest_report`, and publishes it on `/robot/health`. Node 2 receives it through its subscriber callback. Separately, Node 3 sends a request to `/get_robot_health`, and Node 1 returns `self.latest_report` in the service response.
2. **Why Node 2 has no publisher**: Node 2 is a display/logging node. Its only job is to consume `/robot/health` messages and print them to the console.
3. **How Node 3 gets the report**: Node 3 does **not** subscribe to `/robot/health`. Instead, it acts as a service client on `/get_robot_health`, calls `call_async(GetRobotHealth.Request())`, and reads `future.result().report` in `response_callback`.
4. **Camera failure prediction**: After more than 2.0 seconds with no camera message: `lidar_healthy = True`, `imu_healthy = True`, `joint_states_healthy = True`, `camera_healthy = False`, `overall_healthy = False`, `status_message = 'One or more sensors are unhealthy'`.
5. **Changing the timeout**:
   - `timeout = 0.05` (50 ms): Any sensor publishing slower than 20 Hz (for example, a 10 Hz LiDAR or 15 Hz camera) will constantly flip to `False` even when it is working normally (false alarms).
   - `timeout = 30.0` (30 s): If a sensor dies, the robot will keep reporting it as `True` for up to 30 seconds before noticing the failure (too slow for robot safety).
6. **Adding a GPS sensor**:
   - Add `bool gps_healthy` to `robot_health_interfaces/msg/RobotHealth.msg`.
   - Rebuild `robot_health_interfaces`.
   - In `sensor_health_monitor.py`: import `NavSatFix`, add `'gps': None` to `self.last_seen`, add a subscriber for `/gps/fix` and a `gps_callback`, check `gps_healthy` in `check_sensor_health()`, and include it in `all([...])`.
   - Update `robot_health_reporter.py` and `robot_diagnostics.py` to print `gps_healthy`.
7. **Topic vs Service**:
   - `/robot/health` is a **topic** because dashboards, safety nodes, and loggers want a continuous live stream of updates (every 0.5 s) without having to ask repeatedly.
   - `/get_robot_health` is a **service** because a diagnostic tool or operator wants a single snapshot right now (request -> one response) without subscribing to a continuous stream.

---

Next: [07 - Interview Preparation](07-interview-preparation.md)
