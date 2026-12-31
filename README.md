# ROS 2 Robot Health Monitor

![ROS 2 Humble](https://img.shields.io/badge/ROS_2-Humble-22314E?style=flat-square&logo=ros&logoColor=white)
![Python 3.10](https://img.shields.io/badge/Python-3.10-3776AB?style=flat-square&logo=python&logoColor=white)
![RViz2 & Gazebo](https://img.shields.io/badge/Simulation-RViz2_%26_Gazebo-00B4D8?style=flat-square)
![License Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-2ea44f?style=flat-square)

A ROS 2 Humble sensor health monitoring and diagnostic system for a simulated 4WD mobile robot (`my_mobile_robot`). It uses custom ROS 2 interfaces, topic based continuous health reporting, service based on demand diagnostics, and monotonic timeout sensor fault detection.

![Live 3D Robot URDF and Health Diagnostics](screenshots/rviz_live_diagnostics.png)

**Live Simulation Recording:** [Watch `media/robot_health_demo.mp4`](media/robot_health_demo.mp4)

## Problem Statement

An autonomous mobile robot depends on its sensors to move safely. If a LiDAR stops publishing distance scans, an IMU freezes, wheel joint states stop updating, or a camera stream drops, the navigation stack may act on old data or fail without warning.

This project solves that problem by continuously watching four sensor streams on a simulated robot and reporting whether each sensor is still sending fresh data.

## Key Features

- **Custom ROS 2 Interfaces (`robot_health_interfaces`)**:
  - `RobotHealth.msg`: carries a standard header timestamp, four individual sensor health booleans (`lidar_healthy`, `imu_healthy`, `joint_states_healthy`, `camera_healthy`), an `overall_healthy` flag, and a human-readable `status_message`.
  - `GetRobotHealth.srv`: allows any node or CLI tool to request the latest `RobotHealth` report on demand.
- **Sensor Freshness Monitoring (`sensor_health_monitor`)**:
  - Subscribes to `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw` using `qos_profile_sensor_data`.
  - Tracks the last arrival time of each sensor with `time.monotonic()`.
  - Runs a `0.5` second timer that flags any sensor as unhealthy if no message has arrived within `2.0` seconds.
- **Continuous Health Reporting (`robot_health_reporter`)**:
  - Subscribes to `/robot/health` and prints formatted health reports every `0.5` seconds.
- **On-Demand Diagnostics (`robot_diagnostics`)**:
  - Calls `/get_robot_health` asynchronously and prints a diagnostic summary of each sensor and overall robot health.

## System Architecture

![System Architecture](diagrams/system_architecture.png)

### Data Flow Summary

1. The simulated robot in Gazebo Classic publishes `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw`.
2. `sensor_health_monitor` (Node 1) receives messages in four callbacks and records `time.monotonic()` for each sensor.
3. Every `0.5` seconds, a timer checks if `current_time - last_seen <= 2.0` seconds for each sensor.
4. Node 1 updates `self.latest_report` and publishes it to `/robot/health`.
5. `robot_health_reporter` (Node 2) subscribes to `/robot/health` and displays the live report.
6. `robot_diagnostics` (Node 3) calls `/get_robot_health` to fetch `self.latest_report` on demand.

![Communication Flow](diagrams/communication_flow.png)

## ROS 2 Concepts Demonstrated

- ROS 2 workspaces and multi-package layout (`ament_cmake` + `ament_python`)
- Custom message (`.msg`) and service (`.srv`) generation with `rosidl_default_generators`
- Publishers, subscribers, callbacks, and timers in `rclpy`
- Service server and asynchronous service client (`call_async` + `add_done_callback`)
- Quality of Service (`qos_profile_sensor_data` for sensor topics)
- Monotonic clock (`time.monotonic()`) for timeout checks vs ROS clock (`get_clock().now()`) for message headers

## Verified Demo Screenshots

All screenshots below were captured from the live ROS 2 Humble simulation environment running in Ubuntu 22.04.

### Node 1: Sensor Health Monitor
![Node 1 Running](screenshots/node_1_running.png)

### Node 2: Continuous Health Reporter
![Node 2 Running](screenshots/node_2_running.png)

### Node 3: On-Demand Robot Diagnostics
![Node 3 Running](screenshots/node_3_running.png)

### Topic and Service Inspection
![Health Report Topic and Service](screenshots/health_report.png)

### Fault Detection Test (Simulated Camera Outage)
Camera stream `/camera/image_raw` was remapped to an inactive topic while LiDAR, IMU, and Joint States remained connected to Gazebo. Node 1 detected the missing camera stream and set `Camera: False`, `Overall: False`, and `Status: One or more sensors are unhealthy`.

![Fault Detection](screenshots/fault_detection.png)

## Quick Start

Tested on **Ubuntu 22.04** with **ROS 2 Humble**.

### 1. Build the Packages

Copy `src/robot_health_interfaces` and `src/robot_health_monitor` into your ROS 2 workspace `src/` folder (for example, `~/ros2_ws/src/`), then build:

```bash
cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select robot_health_interfaces robot_health_monitor
source install/setup.bash
```

### 2. Start the Simulated Robot

In Terminal 1, launch your robot simulation (for example, `my_mobile_robot`) so `/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw` are publishing:

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 launch my_mobile_robot sim.launch.py
```

### 3. Run the Three Monitoring Nodes

Open three terminals, source `/opt/ros/humble/setup.bash` and `~/ros2_ws/install/setup.bash` in each, and run:

```bash
# Terminal 2: Node 1 (Monitor + Publisher + Service Server)
ros2 run robot_health_monitor sensor_health_monitor

# Terminal 3: Node 2 (Continuous Topic Subscriber)
ros2 run robot_health_monitor robot_health_reporter

# Terminal 4: Node 3 (On-Demand Service Client)
ros2 run robot_health_monitor robot_diagnostics
```

### 4. Inspect Manually with ROS 2 CLI

```bash
ros2 topic echo /robot/health --once
ros2 service call /get_robot_health robot_health_interfaces/srv/GetRobotHealth '{}'
```

## Documentation and Learning Guide

This repository includes a step-by-step learning guide written in simple English:

1. [01 - Understand the Project](docs/01-understand-the-project.md) - The real-world problem, analogies, and final output.
2. [02 - System Architecture](docs/02-system-architecture.md) - Nodes, topics, services, custom interfaces, and full data flow.
3. [03 - Code Walkthrough](docs/03-code-walkthrough.md) - Line-by-line explanation of all three Python nodes and interface files.
4. [04 - Build and Run Guide](docs/04-build-and-run.md) - Exact build, run, CLI inspection, and troubleshooting steps.
5. [05 - Testing and Fault Detection](docs/05-testing-and-fault-detection.md) - Verified healthy tests, fault injection test, and evidence.
6. [06 - ROS 2 Concepts Used and Exercises](docs/06-ros2-concepts-used.md) - Every ROS 2 concept explained using this project, plus self-check exercises.
7. [07 - Interview Preparation](docs/07-interview-preparation.md) - 30-second, 1-minute, and 3-minute pitches, plus technical and debugging Q&A.
8. [08 - Debugging and Engineering Decisions](docs/08-debugging-and-engineering-decisions.md) - Real development issues, investigation methods, fixes, verification, and engineering lessons.

## Repository Structure

![Package Structure](diagrams/package_structure.png)

## Known Limitations and Future Work

See [future_improvements.md](future_improvements.md) for current gaps (such as missing launch file and hardcoded timeout) and planned upgrades for real-robot deployment.

## AI Assistance and Project Development

AI tools were used as a development assistant in this project for troubleshooting, debugging guidance, code review, documentation, and repository organization, not as a replacement for learning ROS 2 fundamentals.

The system was built and tested in a ROS 2 Humble and Gazebo Classic simulation environment (Ubuntu 22.04). As a Robotics Sciences and AI student, I am continuing to strengthen my understanding of the architecture, implementation, and debugging workflow through hands-on practice.

## License

This project is licensed under the Apache 2.0 License. See [LICENSE](LICENSE) for details.
