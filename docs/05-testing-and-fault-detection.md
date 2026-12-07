# 05 - Testing and Fault Detection

All tests below were executed in the live Ubuntu 22.04 / ROS 2 Humble environment with the simulated mobile robot (`my_mobile_robot`) running in Gazebo Classic.

## Summary of Verified Tests

| Test Case | What Was Tested | Expected Result | Actual Result |
| --- | --- | --- | --- |
| 1. Clean Build | `colcon build` on a clean workspace copy containing `robot_health_interfaces` and `robot_health_monitor` | Both packages compile without errors | Passed (`robot_health_interfaces` + `robot_health_monitor` finished cleanly) |
| 2. Node 1 Startup and Service Handling | Started `sensor_health_monitor` and sent a service call to `/get_robot_health` | Node starts and logs client request | Passed |
| 3. Node 2 Continuous Reporting | Started `robot_health_reporter` while Gazebo sensors were active | Prints healthy `RobotHealth` report every 0.5 s | Passed |
| 4. Node 3 On-Demand Diagnostics | Started `robot_diagnostics` | Calls `/get_robot_health` and prints all 4 sensors `HEALTHY` and `ROBOT HEALTHY` | Passed |
| 5. CLI Topic and Service Inspection | Ran `ros2 topic echo /robot/health --once` and `ros2 service call /get_robot_health ...` | Both return valid `RobotHealth` data with ROS timestamp | Passed |
| 6. Sensor Fault Detection (Camera Offline) | Remapped `/camera/image_raw` to an inactive topic while LiDAR, IMU, and Joint States remained live | `camera_healthy` becomes `False`, `overall_healthy` becomes `False`, `status_message` changes to `One or more sensors are unhealthy` | Passed |

## Test Evidence (Real VM Screenshots)

### Test 1: Node 1 (`sensor_health_monitor`) Running and Serving Requests

Node 1 starts up, subscribes to the four sensor topics, and logs `Health report requested by a client` when `/get_robot_health` is called.

![Node 1 Running](../screenshots/node_1_running.png)

### Test 2: Node 2 (`robot_health_reporter`) Receiving Continuous Reports

Node 2 receives live `RobotHealth` messages on `/robot/health` every 0.5 seconds (notice the timestamps `1796621613.89` and `1796621614.39` are 0.5 seconds apart).

![Node 2 Running](../screenshots/node_2_running.png)

### Test 3: Node 3 (`robot_diagnostics`) Calling the Health Service

Node 3 waits for `/get_robot_health`, receives the latest `RobotHealth` report asynchronously, and prints the formatted diagnostic status.

![Node 3 Running](../screenshots/node_3_running.png)

### Test 4: Direct ROS 2 CLI Inspection (`/robot/health` and `/get_robot_health`)

Using standard ROS 2 CLI tools confirms that both the topic message and the service response carry the exact `RobotHealth` structure, including `header.stamp`.

![Health Report CLI Inspection](../screenshots/health_report.png)

### Test 5: Fault Detection Test (Simulated Camera Failure)

To test fault detection safely without stopping the running Gazebo simulation, we launched an isolated instance of `sensor_health_monitor` with ROS 2 topic remapping:

```bash
ros2 run robot_health_monitor sensor_health_monitor --ros-args \
  -r __node:=sensor_health_monitor_fault_test \
  -r /camera/image_raw:=/camera/image_raw_offline \
  -r /robot/health:=/robot/health_fault_test \
  -r /get_robot_health:=/get_robot_health_fault_test
```

Because `/camera/image_raw_offline` has no publisher, `camera_callback` receives no messages while `/scan`, `/imu/data`, and `/joint_states` continue receiving live data from Gazebo.

Then we subscribed with `robot_health_reporter`:

```bash
ros2 run robot_health_monitor robot_health_reporter --ros-args \
  -r /robot/health:=/robot/health_fault_test
```

Result captured from the terminal:
- `LiDAR        : True`
- `IMU          : True`
- `Joint States : True`
- `Camera       : False`
- `Overall      : False`
- `Status       : One or more sensors are unhealthy`

![Fault Detection Test](../screenshots/fault_detection.png)

## How to Test Stale-Data Transition (Healthy to Unhealthy to Healthy)

You can also test a live sensor stopping and restarting:

1. Start Gazebo (`sim.launch.py`), Node 1, and Node 2. Confirm all four sensors show `True`.
2. Stop Gazebo (`Ctrl+C` in Terminal 1).
3. Wait `2.0` seconds. Watch all four sensors flip from `True` to `False` and `Status` change to `One or more sensors are unhealthy`.
4. Start Gazebo again. Within `0.5` seconds of sensor topics resuming, watch all four sensors recover back to `True`.

## What Has Not Yet Been Tested

To keep this report honest and accurate:

- **Physical robot hardware**: Only tested with the Gazebo Classic simulated mobile robot.
- **Automated unit/integration tests**: No custom `pytest` or `launch_testing` suite has been written yet (only default `ament` lint test files exist in `src/robot_health_monitor/test/`).
- **Long-duration stress test**: Not yet benchmarked over multi-hour runs for CPU or memory usage.

---

Next: [06 - ROS 2 Concepts Used and Exercises](06-ros2-concepts-used.md)
