# 04 - Build and Run Guide

All commands in this guide were verified in **Ubuntu 22.04** with **ROS 2 Humble** in workspace `~/ros2_ws`.

## 1. Prerequisites and Dependencies

- **Operating System**: Ubuntu 22.04 LTS
- **ROS 2 Distribution**: ROS 2 Humble (`ros-humble-desktop`)
- **Build Tool**: `colcon` (`python3-colcon-common-extensions`)
- **Standard ROS 2 Packages Used**:
  - `rclpy`
  - `std_msgs`
  - `sensor_msgs`
  - `ament_cmake`
  - `ament_python`
  - `rosidl_default_generators`
  - `rosidl_default_runtime`
- **Simulation (for live sensor topics)**: Gazebo Classic + a robot simulation package (in this environment, `my_mobile_robot` launching `sim.launch.py`) publishing `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw`.

## 2. Workspace Setup and Build

If you are building from this repository, place `src/robot_health_interfaces` and `src/robot_health_monitor` inside your ROS 2 workspace `src/` folder (for example, `~/ros2_ws/src/`).

Then build both packages:

```bash
cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select robot_health_interfaces robot_health_monitor
```

`colcon` automatically detects that `robot_health_monitor` depends on `robot_health_interfaces` and builds `robot_health_interfaces` first.

After building, source the workspace overlay in every terminal you open:

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
```

## 3. Step-by-Step Execution

This system has three separate parts:
1. The **simulated robot** (produces sensor topics).
2. The **monitoring nodes** (watch sensors and report health).
3. **Inspection and service testing** (verify topics and services from the CLI).

Note: `robot_health_monitor` does not currently include a launch file, so each monitoring node is started in its own terminal.

### Part A: Start the Simulated Robot

In **Terminal 1**, start Gazebo and spawn the simulated mobile robot:

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 launch my_mobile_robot sim.launch.py
```

Verify that all four required sensor topics are publishing:

```bash
ros2 topic list -t | grep -E "scan|imu|joint_states|camera/image_raw"
```

Expected topics:
- `/scan [sensor_msgs/msg/LaserScan]`
- `/imu/data [sensor_msgs/msg/Imu]`
- `/joint_states [sensor_msgs/msg/JointState]`
- `/camera/image_raw [sensor_msgs/msg/Image]`

### Part B: Run the Monitoring Nodes

In **Terminal 2**, start **Node 1** (`sensor_health_monitor`):

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 run robot_health_monitor sensor_health_monitor
```

Expected output:

```text
[INFO] [...] [sensor_health_monitor]: Sensor Health Monitor Started!
```

In **Terminal 3**, start **Node 2** (`robot_health_reporter`):

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 run robot_health_monitor robot_health_reporter
```

Expected output (updates every 0.5 seconds):

```text
[INFO] [...] [robot_health_reporter]: Robot Health Reporter Started!
[INFO] [...] [robot_health_reporter]:
            ===== ROBOT HEALTH REPORT =====
            LiDAR       : True
            IMU         : True
            Joint States: True
            Camera      : True
            Overall     : True
            Status      : All sensors are healthy
            ===============================
```

In **Terminal 4**, run **Node 3** (`robot_diagnostics`):

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 run robot_health_monitor robot_diagnostics
```

Expected output:

```text
[INFO] [...] [robot_diagnostics]: Robot Diagnostics Started!
[INFO] [...] [robot_diagnostics]: ========== ROBOT DIAGNOSTICS ==========
[INFO] [...] [robot_diagnostics]: LiDAR        : HEALTHY
[INFO] [...] [robot_diagnostics]: IMU          : HEALTHY
[INFO] [...] [robot_diagnostics]: Joint States : HEALTHY
[INFO] [...] [robot_diagnostics]: Camera       : HEALTHY
[INFO] [...] [robot_diagnostics]: Overall      : ROBOT HEALTHY
[INFO] [...] [robot_diagnostics]: Diagnostic   : All sensors are healthy
[INFO] [...] [robot_diagnostics]: ======================================
```

Press `Ctrl+C` in Terminal 4 when you are done viewing the one-time diagnostic output.

## 4. ROS 2 CLI Inspection Commands

Use these verified commands to inspect the running system:

### List Active Nodes and Inspect Node 1

```bash
ros2 node list
ros2 node info /sensor_health_monitor
```

### Inspect Topics and QoS Profiles

```bash
ros2 topic list -t
ros2 topic info -v /scan
ros2 topic info -v /robot/health
ros2 topic echo /robot/health --once
```

### Inspect Custom Message and Service Definitions

```bash
ros2 interface show robot_health_interfaces/msg/RobotHealth
ros2 interface show robot_health_interfaces/srv/GetRobotHealth
```

### Inspect and Call the Health Service Manually

```bash
ros2 service list -t | grep health
ros2 service call /get_robot_health robot_health_interfaces/srv/GetRobotHealth '{}'
```

## 5. Common Errors and Troubleshooting

### Error 1: `Package 'robot_health_monitor' not found` or `ModuleNotFoundError: No module named 'robot_health_interfaces'`
- **Cause**: You opened a new terminal and forgot to source the workspace install file.
- **Fix**: Run:
  ```bash
  source /opt/ros/humble/setup.bash
  source ~/ros2_ws/install/setup.bash
  ```

### Error 2: All four sensors show `False` (`UNHEALTHY`)
- **Cause**: The simulated robot is not running, or its sensor topic names do not match `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw`.
- **Fix**: Run `ros2 topic list` and `ros2 topic hz /scan` to confirm messages are actually arriving.

### Error 3: `robot_diagnostics` keeps printing `Waiting for Health Monitor Service...`
- **Cause**: Node 1 (`sensor_health_monitor`) is not running yet.
- **Fix**: Start `ros2 run robot_health_monitor sensor_health_monitor` in another terminal. Node 3 will automatically connect once the service appears.

### Error 4: `SetuptoolsDeprecationWarning: setup.py install is deprecated` during `colcon build`
- **Cause**: Standard warning in ROS 2 Humble with Python `ament_python` packages.
- **Fix**: Safe to ignore; the package still builds and installs cleanly.

### Error 5: `WARNING: Be aware that are nodes in the graph that share an exact name`
- **Cause**: Two copies of the same node are running at the same time (for example, running `sensor_health_monitor` in two terminals).
- **Fix**: Stop the duplicate terminal with `Ctrl+C`, or give the second instance a different name with `--ros-args -r __node:=sensor_health_monitor_2`.

---

Next: [05 - Testing and Fault Detection](05-testing-and-fault-detection.md)
