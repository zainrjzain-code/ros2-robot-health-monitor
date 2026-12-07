# 01 - Understand the Project

Before reading a single line of ROS 2 code, let us understand the real-world robotics problem this project solves.

## What Problem Are We Solving?

A mobile robot cannot see, feel, or balance on its own. It depends on sensors:

- **LiDAR**: measures distances to walls and obstacles around the robot.
- **IMU (Inertial Measurement Unit)**: measures orientation, rotation rate, and acceleration.
- **Joint States (Wheel Encoders)**: tell the robot how much its wheels have turned.
- **Camera**: captures images of what is in front of the robot.

In a real or simulated robot, sensors run as separate hardware drivers or software nodes. Any one of them can fail at any time:

- A USB cable can come loose.
- A sensor driver can crash.
- A network link can drop packets.
- A simulation plugin can stop publishing.

If nobody is watching these sensor streams, the robot might keep driving forward using old data or no data at all.

## A Simple Everyday Analogy

Think about the dashboard in a car.

When you drive a car, you do not open the hood every second to check if the engine is overheating or if the battery is charging. Instead, a monitoring system checks those parts continuously in the background:

1. **Continuous dashboard display**: You can glance at the dashboard anytime and see the live status.
2. **Diagnostic scanner**: When a mechanic plugs in a scanner, they can ask for the latest health report on demand.

This ROS 2 project works in the exact same way:

- **Node 1 (`sensor_health_monitor`)** is the monitoring computer. It listens to all four robot sensors and checks whether each sensor is still sending fresh data.
- **Node 2 (`robot_health_reporter`)** is the live dashboard. It receives the continuous health report every 0.5 seconds and prints it on screen.
- **Node 3 (`robot_diagnostics`)** is the mechanic's scanner. Whenever you run it, it sends a request to Node 1 and gets the latest health report back.

## What Can Happen If a Sensor Stops Publishing?

Imagine a delivery robot moving down a hallway:

- If **LiDAR** stops publishing, the robot may fail to notice a person or a wall in front of it.
- If the **IMU** stops publishing, the robot may lose track of which way it is turning.
- If **Joint States** stop publishing, the robot cannot compute wheel odometry or update its wheel positions in TF.
- If the **Camera** stops publishing, any vision-based detection (lane following, sign reading, obstacle recognition) stops working.

The first step toward robot safety is **detecting the failure quickly**. You cannot stop a robot safely or alert a human operator if you do not know a sensor went silent.

## What Are We Trying to Achieve?

In this project, we want to build a clean, modular ROS 2 monitoring system that:

1. Listens to four real sensor topics from a simulated mobile robot (`/scan`, `/imu/data`, `/joint_states`, and `/camera/image_raw`).
2. Checks whether each sensor has sent a message within the last **2.0 seconds**.
3. Publishes a structured health report on a custom ROS 2 topic (`/robot/health`) every **0.5 seconds**.
4. Provides a custom ROS 2 service (`/get_robot_health`) so another node or user can request the latest report on demand.
5. Marks the robot as unhealthy as soon as any one sensor stops sending fresh data.

## What Is the Final Output?

When all four sensors are publishing normally, the continuous reporter prints:

```text
===== ROBOT HEALTH REPORT =====
LiDAR       : True
IMU         : True
Joint States: True
Camera      : True
Overall     : True
Status      : All sensors are healthy
===============================
```

When a sensor stops publishing (for example, the camera goes offline for more than 2.0 seconds), the output changes automatically:

```text
===== ROBOT HEALTH REPORT =====
LiDAR       : True
IMU         : True
Joint States: True
Camera      : False
Overall     : False
Status      : One or more sensors are unhealthy
===============================
```

And when you run the on-demand diagnostic node (`robot_diagnostics`), it requests the latest report through the `/get_robot_health` service and prints:

```text
========== ROBOT DIAGNOSTICS ==========
LiDAR        : HEALTHY
IMU          : HEALTHY
Joint States : HEALTHY
Camera       : HEALTHY
Overall      : ROBOT HEALTHY
Diagnostic   : All sensors are healthy
======================================
```

## Real-World Use of This System

Almost every production robot (warehouse AMRs, delivery robots, autonomous vehicles, drones) has a health monitor or watchdog layer like this. In larger systems, the health report feeds into:

- A safety supervisor that slows down or stops the robot when a critical sensor fails.
- A fleet dashboard that alerts human operators.
- A logging system that records when and why a fault happened.

---

Next: [02 - System Architecture](02-system-architecture.md)
