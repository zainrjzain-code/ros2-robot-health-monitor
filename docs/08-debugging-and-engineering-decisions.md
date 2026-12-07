# 08 - Debugging and Engineering Decisions

This document records the real build errors, runtime investigations, QoS checks, and verification tests encountered while developing and inspecting this project in **Ubuntu 22.04**, **ROS 2 Humble**, and **Gazebo Classic**.

Each entry is labeled clearly as an **Actual Bug**, an **Investigation**, or a **Verification Test**, so there is no confusion between real defects, normal engineering checks, and planned upgrades (see [future_improvements.md](../future_improvements.md)).

---

## Issue 1: Incorrect Python Executable Mapping in `setup.py` for Node 2 (Actual Bug)

### Problem
After creating `robot_health_reporter.py` (Node 2) and adding it to `src/robot_health_monitor/setup.py`, launching `robot_health_reporter` started Node 1 (`sensor_health_monitor`) instead of Node 2.

### Symptoms
Confirmed directly from the ROS 2 runtime log `~/.ros/log/python3_179959_1796618586256.log` (recorded at `2026-12-07 04:43:06` UTC, right after the `04:42:06` build):
```text
[INFO] [1796618586.738400390] [sensor_health_monitor]: Sensor Health Monitor Started!
```
Instead of printing `Robot Health Reporter Started!` and displaying incoming `/robot/health` messages, the executable launched `sensor_health_monitor`.

### Investigation
Comparing the `colcon` build logs and ROS 2 runtime logs confirmed the exact timeline on `2026-12-07`:
1. `build_2026-12-07_04-42-06`: copied `robot_health_reporter.py` into `install/` and generated `entry_points.txt`.
2. `~/.ros/log/python3_179959_1796618586256.log` (`04:43:06`): running the newly installed Node 2 executable printed `Sensor Health Monitor Started!` instead of `Robot Health Reporter Started!`.
3. `build_2026-12-07_04-46-36` (four minutes later): rebuilt `robot_health_monitor` **without** modifying `robot_health_reporter.py` (`running build_py` did not copy any `.py` file), while rewriting `robot_health_monitor.egg-info/entry_points.txt` and reinstalling the `robot_health_reporter` script.
4. `~/.ros/log/python3_180145_1796618821834.log` (`04:47:02`): immediately after the `04:46:36` rebuild, running `robot_health_reporter` printed `Robot Health Reporter Started!` and live `ROBOT HEALTH REPORT` blocks every `0.5` seconds.

### Commands or Tools Used
```bash
cd ~/ros2_ws
colcon build --packages-select robot_health_monitor
source ~/ros2_ws/install/setup.bash
ros2 run robot_health_monitor robot_health_reporter
```

### Root Cause
In `src/robot_health_monitor/setup.py`, the `console_scripts` entry for `robot_health_reporter` pointed to `robot_health_monitor.sensor_health_monitor:main` (the first node's module) instead of `robot_health_monitor.robot_health_reporter:main`.

### Solution
Corrected `entry_points` in `src/robot_health_monitor/setup.py` so each executable maps to its own Python module and `main` function:

```python
entry_points={
    'console_scripts': [
        'sensor_health_monitor = robot_health_monitor.sensor_health_monitor:main',
        'robot_health_reporter = robot_health_monitor.robot_health_reporter:main',
        'robot_diagnostics = robot_health_monitor.robot_diagnostics:main',
    ],
},
```

Then rebuilt `robot_health_monitor` (`build_2026-12-07_04-46-36`) and sourced `install/setup.bash`.

### Verification
- Confirmed in `~/.ros/log/python3_180145_1796618821834.log` (`04:47:02`):
  ```text
  [INFO] [1796618822.665386096] [robot_health_reporter]: Robot Health Reporter Started!
  [INFO] [1796618823.543514308] [robot_health_reporter]:
              ===== ROBOT HEALTH REPORT =====
              LiDAR       : True
              IMU         : True
              Joint States: True
              Camera      : True
              Overall     : True
              Status      : All sensors are healthy
              ===============================
  ```
- Also verified in live terminal capture [screenshots/node_2_running.png](../screenshots/node_2_running.png).

### What I Learned
In ROS 2 `ament_python` packages, copy-pasting an entry in `setup.py` without updating the module path makes `ros2 run` silently launch the wrong node. Always verify the node name in `[INFO] [...] [<node_name>]` log output after adding a new console script.

---

## Issue 2: Duplicate Package Directory and Invalid XML in `robot_health_interfaces/package.xml` (Actual Bug)

### Problem
Early builds of the custom interface package `robot_health_interfaces` failed during `colcon` package discovery and CMake configuration.

### Symptoms
Confirmed directly from `~/ros2_ws/log/` build logs on `2026-12-06`:
1. In `build_2026-12-06_18-02-40` and `build_2026-12-06_18-04-57`:
   ```text
   ERROR:colcon:colcon build: Duplicate package names not supported:
   - robot_health_interfaces:
     - robot_health_interfaces
     - src/robot_health_interfaces
   ```
2. In `build_2026-12-06_18-05-53`:
   ```text
   catkin_pkg.package.InvalidPackage: Error(s) in package '/home/ubuntu/ros2_ws/src/robot_health_interfaces/package.xml':
   The manifest contains invalid XML:
   XML or text declaration not at start of entity: line 2, column 0
   ```
3. In `build_2026-12-06_18-10-00`:
   ```text
   catkin_pkg.package.InvalidPackage: Error(s) in package '/home/ubuntu/ros2_ws/src/robot_health_interfaces/package.xml':
   The manifest contains invalid XML:
   junk after document element: line 24, column 0
   ```

### Investigation
Inspected the `colcon` build logs (`logger_all.log` and `robot_health_interfaces/stdout_stderr.log`) and checked `src/robot_health_interfaces/package.xml` and the workspace root directory.

### Commands or Tools Used
```bash
cd ~/ros2_ws
colcon build --packages-select robot_health_interfaces
```

### Root Cause
1. A duplicate `robot_health_interfaces` directory existed at the workspace root (`~/ros2_ws/robot_health_interfaces`) alongside `~/ros2_ws/src/robot_health_interfaces`.
2. During manual editing of `src/robot_health_interfaces/package.xml`, a leading blank line appeared before `<?xml version="1.0"?>`, and later leftover text remained after the closing `</package>` tag on line 24.

### Solution
1. Removed the duplicate package folder outside `src/`.
2. Cleaned `src/robot_health_interfaces/package.xml` so `<?xml version="1.0"?>` starts on line 1, column 0 and nothing follows `</package>`.

### Verification
- `build_2026-12-06_18-11-28` succeeded cleanly.
- A subsequent clean-room `colcon build` on a fresh copy of `robot_health_interfaces` and `robot_health_monitor` also passed without errors (see Issue 3 below).

### What I Learned
Always create ROS 2 packages inside `~/ros2_ws/src/`, never at the workspace root, and validate XML formatting strictly in `package.xml` because `catkin_pkg` rejects any leading blank lines before `<?xml ...?>` or trailing text after `</package>`.

---

## Issue 3: Custom Interface Package and Multi-Package Build Verification (Verification Test)

### Problem
Needed to confirm that `robot_health_interfaces` (`ament_cmake`) and `robot_health_monitor` (`ament_python`) build cleanly together from scratch without relying on stale files in `~/ros2_ws/build` or `~/ros2_ws/install`.

### Symptoms
This was a verification test rather than a runtime failure. During the build of `robot_health_monitor`, `setuptools` printed a deprecation warning on `stderr`:
```text
/usr/lib/python3/dist-packages/setuptools/command/install.py:34: SetuptoolsDeprecationWarning: setup.py install is deprecated. Use build and pip and other standards-based tools.
```

### Investigation
Copied only `src/robot_health_interfaces` and `src/robot_health_monitor` into an isolated temporary workspace (`/tmp/verify_health_ws`) and ran a clean `colcon build` with only `/opt/ros/humble/setup.bash` sourced.

### Commands or Tools Used
```bash
mkdir -p /tmp/verify_health_ws/src
cp -r ~/ros2_ws/src/robot_health_interfaces /tmp/verify_health_ws/src/
cp -r ~/ros2_ws/src/robot_health_monitor /tmp/verify_health_ws/src/
cd /tmp/verify_health_ws
source /opt/ros/humble/setup.bash
colcon build
```

### Root Cause
No bug was present in the final package layout. The `SetuptoolsDeprecationWarning` is a known ROS 2 Humble packaging warning produced by `ament_python` builds and does not indicate a build failure.

### Solution
Confirmed that `<depend>robot_health_interfaces</depend>` in `src/robot_health_monitor/package.xml` allows `colcon` to order the build automatically (`robot_health_interfaces` first, then `robot_health_monitor`).

### Verification
`colcon build` completed with exit code `0`:
- `Finished <<< robot_health_interfaces [46.7s]`
- `Finished <<< robot_health_monitor [4.70s]`
- `Summary: 2 packages finished [55.6s]`

See [04 - Build and Run Guide](04-build-and-run.md) for the exact build commands.

### What I Learned
Testing a clean build in an isolated workspace proves that package dependencies in `package.xml` and `CMakeLists.txt` are self-contained and reproducible on another machine.

---

## Issue 4: ROS 2 Node, Topic, and Service Graph Inspection (Investigation)

### Problem
Needed to verify that all live node names, topic names, message types, and service names in the running ROS 2 Humble simulation matched the implementation in Python.

### Symptoms
While inspecting `ros2 node list`, ROS 2 printed a real graph warning in the VM:
```text
WARNING: Be aware that are nodes in the graph that share an exact name, this can have unintended side effects.
```
Inspection showed two `/robot_state_publisher` nodes and two `/turtlesim` nodes left running from earlier sessions in the same VM.

### Investigation
Queried the active ROS 2 graph using CLI inspection tools and compared the output against `sensor_health_monitor.py`, `robot_health_reporter.py`, and `robot_diagnostics.py`.

### Commands or Tools Used
```bash
ros2 node list
ros2 node info /sensor_health_monitor
ros2 topic list -t
ros2 service list -t | grep -E "health|scan|imu|camera|joint"
ros2 interface show robot_health_interfaces/msg/RobotHealth
ros2 interface show robot_health_interfaces/srv/GetRobotHealth
ros2 topic echo /robot/health --once
ros2 service call /get_robot_health robot_health_interfaces/srv/GetRobotHealth '{}'
```

### Root Cause
- The health monitoring nodes themselves (`/sensor_health_monitor`, `/robot_diagnostics`) matched the expected topic and service names (`/scan`, `/imu/data`, `/joint_states`, `/camera/image_raw`, `/robot/health`, `/get_robot_health`).
- The duplicate-node warning came from unrelated background simulation/turtlesim processes still running in the VM, not from `robot_health_monitor`.

### Solution
Documented the exact verified ROS graph in [02 - System Architecture](02-system-architecture.md) and added a troubleshooting note about duplicate node names in [04 - Build and Run Guide](04-build-and-run.md).

### Verification
- `ros2 node info /sensor_health_monitor` confirmed all 4 subscribers, the `/robot/health` publisher, and the `/get_robot_health` service server.
- `ros2 topic echo /robot/health --once` and `ros2 service call /get_robot_health ...` both returned valid `RobotHealth` reports with `overall_healthy: true` (captured in [screenshots/health_report.png](../screenshots/health_report.png)).

### What I Learned
Always check `ros2 node list` and `ros2 node info` when debugging a ROS 2 workspace. Leftover background nodes from previous terminal sessions can pollute the ROS graph and cause confusing warnings.

---

## Issue 5: QoS Compatibility Between Gazebo `RELIABLE` Publishers and `BEST_EFFORT` Monitor Subscribers (Investigation)

### Problem
Needed to verify whether subscribing with `qos_profile_sensor_data` (`BEST_EFFORT`) in `sensor_health_monitor.py` was compatible with the Gazebo Classic sensor plugins, and understand why messages were delivered cleanly.

### Symptoms
No failure occurred; this was a targeted ROS 2 DDS QoS investigation.

### Investigation
Ran verbose topic inspection on `/scan` and `/robot/health` while Gazebo and `sensor_health_monitor` were running.

### Commands or Tools Used
```bash
ros2 topic info -v /scan
ros2 topic info -v /robot/health
```

Observed output for `/scan`:
- Publisher (`gazebo_ros_lidar`): `Reliability: RELIABLE`, `Durability: VOLATILE`
- Subscription (`sensor_health_monitor`): `Reliability: BEST_EFFORT`, `Durability: VOLATILE`

Observed output for `/robot/health`:
- Publisher (`sensor_health_monitor`): `Reliability: RELIABLE`, `Durability: VOLATILE`
- Subscription (`_ros2cli_*` / `robot_health_reporter`): `Reliability: RELIABLE`, `Durability: VOLATILE`

### Root Cause
In ROS 2 DDS QoS matching rules, a `RELIABLE` publisher is compatible with a `BEST_EFFORT` subscriber, whereas a `BEST_EFFORT` publisher cannot deliver messages to a `RELIABLE` subscriber.

### Solution
Kept `qos_profile_sensor_data` on all four sensor subscribers in `sensor_health_monitor.py` so the monitor works with both `RELIABLE` Gazebo plugins and `BEST_EFFORT` physical sensor drivers, while keeping default `RELIABLE` QoS (depth `10`) on `/robot/health`.

### Verification
Confirmed `Publisher count: 1` and `Subscription count: 1` on `/scan`, with `lidar_healthy: true` continuously reported on `/robot/health`.

### What I Learned
Using `qos_profile_sensor_data` on sensor subscribers is a practical defensive choice in ROS 2 because it prevents silent QoS mismatch bugs when moving from simulation (`RELIABLE` plugins) to real hardware (`BEST_EFFORT` drivers).

---

## Issue 6: Camera Fault Injection Using Topic Remapping (Verification Test)

### Problem
Needed to prove that `sensor_health_monitor` actually detects a missing sensor stream and flips `camera_healthy` and `overall_healthy` to `False` without shutting down the running Gazebo simulation.

### Symptoms
This was a controlled fault-injection test, not an unexpected bug.

### Investigation
Used ROS 2 command-line remapping (`--ros-args -r`) to launch an isolated test instance of `sensor_health_monitor` whose `/camera/image_raw` subscription pointed to an inactive topic (`/camera/image_raw_offline`), while `/scan`, `/imu/data`, and `/joint_states` stayed connected to the live Gazebo robot.

### Commands or Tools Used
```bash
# Isolated monitor with camera topic remapped to an inactive topic
ros2 run robot_health_monitor sensor_health_monitor --ros-args \
  -r __node:=sensor_health_monitor_fault_test \
  -r /camera/image_raw:=/camera/image_raw_offline \
  -r /robot/health:=/robot/health_fault_test \
  -r /get_robot_health:=/get_robot_health_fault_test

# Reporter listening to the isolated fault-test health topic
ros2 run robot_health_monitor robot_health_reporter --ros-args \
  -r /robot/health:=/robot/health_fault_test
```

### Root Cause
Because no node published to `/camera/image_raw_offline`, `camera_callback` never ran, `self.last_seen['camera']` remained `None`, and `is_sensor_healthy('camera', current_time, 2.0)` returned `False`.

### Solution
No code change was needed; this confirmed the timeout/missing-stream logic works as designed.

### Verification
`robot_health_reporter` logged:
- `LiDAR: True`, `IMU: True`, `Joint States: True`, `Camera: False`
- `Overall: False`
- `Status: One or more sensors are unhealthy`

Full test summary and screenshot evidence are documented in [05 - Testing and Fault Detection](05-testing-and-fault-detection.md).

### What I Learned
ROS 2 topic remapping (`-r`) is a fast, safe way to test sensor failure paths in isolation without modifying source code or stopping a live simulation.

---

## Summary of Open Gaps (Not Yet Fixed)

During code inspection, a few non-blocking design gaps were identified and intentionally left unmodified so the working codebase stays untouched:

- `robot_diagnostics.py` does not catch `KeyboardInterrupt` in `main()` and continues spinning after printing its one-time service response.
- `timeout = 2.0` and timer period `0.5` are hardcoded in `sensor_health_monitor.py` rather than ROS 2 parameters.
- `robot_health_monitor` does not yet have a launch file, and its `package.xml` / `setup.py` still contain placeholder `TODO` metadata.

These items are tracked in [future_improvements.md](../future_improvements.md).
