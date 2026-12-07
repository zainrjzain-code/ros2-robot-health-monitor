# 02 - System Architecture

This document explains how all parts of the project connect together in ROS 2.

## System Sketch

![System Architecture](../diagrams/system_architecture.png)

Here is the same architecture as a Mermaid diagram:

```mermaid
flowchart LR
    subgraph SIM["Simulated Mobile Robot (Gazebo Classic)"]
        L["/gazebo_ros_lidar"]
        I["/gazebo_ros_imu"]
        J["/wheel_joint_state_publisher"]
        C["/gazebo_ros_rgb_camera"]
    end

    subgraph MON["robot_health_monitor (ament_python)"]
        N1["Node 1: /sensor_health_monitor"]
        N2["Node 2: /robot_health_reporter"]
        N3["Node 3: /robot_diagnostics"]
    end

    subgraph IF["robot_health_interfaces (ament_cmake)"]
        M["msg/RobotHealth.msg"]
        S["srv/GetRobotHealth.srv"]
    end

    L -->|"/scan (LaserScan)"| N1
    I -->|"/imu/data (Imu)"| N1
    J -->|"/joint_states (JointState)"| N1
    C -->|"/camera/image_raw (Image)"| N1

    N1 -->|"/robot/health (RobotHealth, 2 Hz)"| N2
    N3 -.->|"Request: /get_robot_health"| N1
    N1 -->|"Response: RobotHealth report"| N3
    M -.-> N1
    S -.-> N1
```

## Explaining the Sketch Step by Step

1. **Simulated Robot (Left Side)**:
   Gazebo Classic runs the `my_mobile_robot` simulation. Four Gazebo plugins publish live sensor data on standard ROS 2 topics:
   - `/gazebo_ros_lidar` publishes to `/scan` (`sensor_msgs/msg/LaserScan`)
   - `/gazebo_ros_imu` publishes to `/imu/data` (`sensor_msgs/msg/Imu`)
   - `/wheel_joint_state_publisher` publishes to `/joint_states` (`sensor_msgs/msg/JointState`)
   - `/gazebo_ros_rgb_camera` publishes to `/camera/image_raw` (`sensor_msgs/msg/Image`)

2. **Node 1: `/sensor_health_monitor` (Center)**:
   This is the core node of the system. It has four roles at the same time:
   - **Subscriber** to all four sensor topics (using `qos_profile_sensor_data`).
   - **Timer-driven checker** that runs every `0.5` seconds and checks if each sensor was seen within the last `2.0` seconds.
   - **Publisher** that sends the latest `RobotHealth` message on `/robot/health`.
   - **Service Server** that listens on `/get_robot_health` and returns the latest stored `RobotHealth` message whenever a client asks.

3. **Node 2: `/robot_health_reporter` (Bottom Right)**:
   - **Subscriber** to `/robot/health`.
   - Does **not** publish anything and does **not** use a service.
   - Simply prints each incoming `RobotHealth` message to the terminal in a readable format.

4. **Node 3: `/robot_diagnostics` (Top Right)**:
   - **Service Client** for `/get_robot_health`.
   - Waits until the service is available, sends an empty `GetRobotHealth.Request()`, receives `response.report`, and prints a diagnostic summary.

5. **Custom Interface Package: `robot_health_interfaces` (Bottom Left)**:
   Defines the shared data format used by all three nodes:
   - `msg/RobotHealth.msg`: defines the structure of a health report.
   - `srv/GetRobotHealth.srv`: defines the request (empty) and response (`RobotHealth report`) for the health query service.

## Exact ROS 2 Communication Table

| Component | Name in ROS Graph | Role | Topic or Service | Message or Service Type |
| --- | --- | --- | --- | --- |
| Gazebo LiDAR | `/gazebo_ros_lidar` | Publisher | `/scan` | `sensor_msgs/msg/LaserScan` |
| Gazebo IMU | `/gazebo_ros_imu` | Publisher | `/imu/data` | `sensor_msgs/msg/Imu` |
| Gazebo Wheel Joints | `/wheel_joint_state_publisher` | Publisher | `/joint_states` | `sensor_msgs/msg/JointState` |
| Gazebo Camera | `/gazebo_ros_rgb_camera` | Publisher | `/camera/image_raw` | `sensor_msgs/msg/Image` |
| Node 1 | `/sensor_health_monitor` | 4 Subscribers | `/scan`, `/imu/data`, `/joint_states`, `/camera/image_raw` | `LaserScan`, `Imu`, `JointState`, `Image` |
| Node 1 | `/sensor_health_monitor` | Publisher | `/robot/health` | `robot_health_interfaces/msg/RobotHealth` |
| Node 1 | `/sensor_health_monitor` | Service Server | `/get_robot_health` | `robot_health_interfaces/srv/GetRobotHealth` |
| Node 2 | `/robot_health_reporter` | Subscriber | `/robot/health` | `robot_health_interfaces/msg/RobotHealth` |
| Node 3 | `/robot_diagnostics` | Service Client | `/get_robot_health` | `robot_health_interfaces/srv/GetRobotHealth` |

## Complete Data Flow (Step by Step)

![Communication Flow](../diagrams/communication_flow.png)

Let us trace one complete cycle from start to finish:

1. **The simulated robot publishes sensor data**:
   Gazebo publishes messages continuously on `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw`.
2. **Node 1 receives the data**:
   Each of the four subscribers in `sensor_health_monitor` receives messages from its assigned topic.
3. **Each callback records the latest arrival time**:
   When a message arrives on `/scan`, `lidar_callback` saves `time.monotonic()` into `self.last_seen['lidar']`. The same happens for `imu`, `joint_states`, and `camera`.
4. **A timer checks sensor freshness every 0.5 seconds**:
   Every 0.5 seconds, ROS 2 calls `check_sensor_health()`. It gets `current_time = time.monotonic()` and checks `current_time - last_time <= 2.0` for each sensor.
5. **Node 1 updates `self.latest_report`**:
   It sets `lidar_healthy`, `imu_healthy`, `joint_states_healthy`, and `camera_healthy`. Then it sets `overall_healthy = all([...])`, sets `status_message`, and stamps `header.stamp` with the current ROS clock time.
6. **Node 1 publishes the report**:
   `self.health_pub.publish(self.latest_report)` sends the message onto `/robot/health`.
7. **Node 2 receives and displays the report**:
   `robot_health_reporter` receives the message in `health_callback(msg)` and logs the formatted table.
8. **Node 3 requests the latest report through the service**:
   When `robot_diagnostics` runs, it sends an empty request to `/get_robot_health` using `call_async(request)`.
9. **Node 1 sends the report in the service response**:
   Node 1 executes `handle_health_request(request, response)`, sets `response.report = self.latest_report`, and returns `response`. Node 3 prints the received report in `response_callback(future)`.

## What Happens When a Sensor Stops Publishing?

Suppose the camera stops publishing on `/camera/image_raw`:

1. `camera_callback` stops being called.
2. `self.last_seen['camera']` stops updating (it stays stuck at the last timestamp when an image arrived, or stays `None` if it never arrived).
3. Meanwhile, the `0.5` second timer keeps running `check_sensor_health()`.
4. Once `current_time - self.last_seen['camera']` becomes greater than `2.0` seconds:
   - `is_sensor_healthy('camera', current_time, 2.0)` returns `False`.
   - `self.latest_report.camera_healthy` becomes `False`.
   - `self.latest_report.overall_healthy` becomes `False` (because `all([...])` requires all four sensors to be `True`).
   - `self.latest_report.status_message` changes to `'One or more sensors are unhealthy'`.
5. Node 1 publishes this updated unhealthy report on `/robot/health`, so Node 2 displays the fault immediately.
6. Any new call to `/get_robot_health` (from Node 3 or CLI) also receives this updated unhealthy report.
7. If the camera starts publishing again later, `camera_callback` updates `self.last_seen['camera']`, and on the next `0.5` second timer tick, `camera_healthy` automatically recovers back to `True`.

## Package Structure

![Package Structure](../diagrams/package_structure.png)

We separate the project into two ROS 2 packages on purpose:

- **`robot_health_interfaces` (`ament_cmake`)**: holds `.msg` and `.srv` files. ROS 2 interface generation (`rosidl_default_generators`) uses CMake, even when the nodes are written in Python.
- **`robot_health_monitor` (`ament_python`)**: holds the three Python nodes. It depends on `robot_health_interfaces` to import `RobotHealth` and `GetRobotHealth`.

Keeping interfaces in their own package is a standard ROS 2 best practice because other packages (in Python or C++) can share the same message and service types without depending on the monitoring node code.

---

Next: [03 - Code Walkthrough](03-code-walkthrough.md)
