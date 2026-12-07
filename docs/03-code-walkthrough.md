# 03 - Code Walkthrough

This walkthrough explains the actual code in `src/robot_health_interfaces` and `src/robot_health_monitor`, broken into small, easy-to-follow sections.

---

## Part 1: Custom Interfaces (`robot_health_interfaces`)

```mermaid
flowchart LR
    M["msg/RobotHealth.msg\n(header + 4 sensor bools + overall + status)"]
    S["srv/GetRobotHealth.srv\n(Empty Request -> RobotHealth Response)"]
    C["CMakeLists.txt\n(rosidl_generate_interfaces)"]
    M --> C
    S --> C
    C -->|"Generated Python & C++ types"| PKG["robot_health_monitor nodes"]
```

### 1.1 Custom Message: `msg/RobotHealth.msg`

File: `src/robot_health_interfaces/msg/RobotHealth.msg`

```text
std_msgs/Header header

bool lidar_healthy
bool imu_healthy
bool joint_states_healthy
bool camera_healthy

bool overall_healthy
string status_message
```

- **What it does**: Defines a custom ROS 2 message type named `RobotHealth`.
- **Why it is needed**: Standard ROS 2 messages like `std_msgs/String` only carry raw text. A custom message gives every sensor its own typed boolean field so other nodes can check `msg.lidar_healthy` directly without parsing strings.
- **What happens if removed**: `robot_health_monitor` will fail to import `RobotHealth`, and neither `/robot/health` nor `/get_robot_health` can work.
- **ROS 2 concept**: `std_msgs/Header` is a standard ROS 2 header containing `stamp` (time) and `frame_id` (coordinate frame name).

### 1.2 Custom Service: `srv/GetRobotHealth.srv`

File: `src/robot_health_interfaces/srv/GetRobotHealth.srv`

```text
---
RobotHealth report
```

- **What it does**: Defines a ROS 2 service with an empty request (above `---`) and a `RobotHealth` object named `report` as the response (below `---`).
- **Why it is needed**: A client asking "how is the robot right now?" does not need to send any input arguments, so the request is empty. The server replies with the complete `RobotHealth` report.
- **What happens if removed**: `GetRobotHealth` will not be generated, breaking both the service server in Node 1 and the service client in Node 3.

### 1.3 Interface Build Configuration: `CMakeLists.txt`

File: `src/robot_health_interfaces/CMakeLists.txt`

```cmake
find_package(ament_cmake REQUIRED)
find_package(std_msgs REQUIRED)
find_package(rosidl_default_generators REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/RobotHealth.msg"
  "srv/GetRobotHealth.srv"
  DEPENDENCIES std_msgs
)
```

- **What it does**: Tells `colcon` and `rosidl_default_generators` to generate Python and C++ classes from `RobotHealth.msg` and `GetRobotHealth.srv`.
- **Why `DEPENDENCIES std_msgs` is required**: Because `RobotHealth.msg` uses `std_msgs/Header`. Without this line, interface generation fails.

---

## Part 2: Node 1 - `sensor_health_monitor.py`

File: `src/robot_health_monitor/robot_health_monitor/sensor_health_monitor.py`

```mermaid
flowchart LR
    S1["/scan (LaserScan)"] --> CB["4 Sensor Callbacks\nsave time.monotonic()"]
    S2["/imu/data (Imu)"] --> CB
    S3["/joint_states (JointState)"] --> CB
    S4["/camera/image_raw (Image)"] --> CB
    CB --> MEM["self.last_seen"]
    MEM --> TMR["0.5 s Timer\ncheck_sensor_health()\nelapsed <= 2.0 s"]
    TMR --> REP["self.latest_report\n(RobotHealth)"]
    REP -->|"Publish 2 Hz"| TOP["/robot/health"]
    REP -->|"Service Response"| SRV["/get_robot_health"]
```

This node is organized into 10 clear sections. Let us walk through each one.

### Section 1: Imports and Node Class Setup

```python
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import LaserScan
from sensor_msgs.msg import Imu
from sensor_msgs.msg import JointState
from sensor_msgs.msg import Image

from robot_health_interfaces.msg import RobotHealth
from robot_health_interfaces.srv import GetRobotHealth
```

- **What it does**: Imports Python's `time` module, ROS 2 Python client library (`rclpy`), sensor QoS profile, the four standard sensor message types, and our two custom interfaces.
- **Important detail**: `super().__init__('sensor_health_monitor')` registers this node in the ROS 2 graph under the name `/sensor_health_monitor`.

### Section 2: Internal Memory (PATCH 1)

```python
self.last_seen = {
    'lidar': None,
    'imu': None,
    'joint_states': None,
    'camera': None
}

self.latest_report = RobotHealth()
```

- **What it does**: Creates two member variables inside the node:
  - `self.last_seen`: a Python dictionary storing the last time each sensor sent a message. All start as `None` (no message received yet).
  - `self.latest_report`: a `RobotHealth` message object stored in memory.
- **Why it is needed**: Sensor callbacks run at different times from the timer and service callback. Storing timestamps in `self.last_seen` and the report in `self.latest_report` lets all callbacks share the latest state cleanly.
- **What happens if removed**: The timer would have no record of when sensors were last seen, and the service server would have no report to return.

### Section 3: Sensor Subscribers (PATCH 2)

```python
self.lidar_sub = self.create_subscription(
    LaserScan,
    '/scan',
    self.lidar_callback,
    qos_profile_sensor_data
)

self.imu_sub = self.create_subscription(
    Imu,
    '/imu/data',
    self.imu_callback,
    qos_profile_sensor_data
)

self.joint_sub = self.create_subscription(
    JointState,
    '/joint_states',
    self.joint_callback,
    qos_profile_sensor_data
)

self.camera_sub = self.create_subscription(
    Image,
    '/camera/image_raw',
    self.camera_callback,
    qos_profile_sensor_data
)
```

- **What it does**: Creates four ROS 2 subscribers listening to the simulated robot's sensor topics.
- **Why `qos_profile_sensor_data` is used**: Sensor streams often use `BEST_EFFORT` reliability to reduce latency. In ROS 2, a `BEST_EFFORT` subscriber can connect to both `BEST_EFFORT` publishers and `RELIABLE` publishers (like Gazebo plugins). If you used a `RELIABLE` subscriber instead, it would fail to receive messages from `BEST_EFFORT` hardware drivers.
- **What happens if removed**: Node 1 would never receive sensor messages, and every sensor would stay `False`.

### Section 4: Health Publisher, Service Server, and Timer (PATCH 3, 4, 5)

```python
self.health_pub = self.create_publisher(
    RobotHealth,
    '/robot/health',
    10
)

self.health_service = self.create_service(
    GetRobotHealth,
    '/get_robot_health',
    self.handle_health_request
)

self.timer = self.create_timer(
    0.5,
    self.check_sensor_health
)
```

- **What it does**:
  - Creates a publisher on `/robot/health` with queue depth `10`.
  - Creates a service server on `/get_robot_health` that calls `handle_health_request` when a client sends a request.
  - Creates a timer that calls `check_sensor_health` every `0.5` seconds (2 Hz).
- **Why the timer is needed**: If a sensor stops publishing, its subscriber callback stops running! You cannot detect silence inside a callback that never runs. The timer keeps running on its own schedule even when all sensors go silent.
- **What happens if the timer is removed**: `check_sensor_health` would never run, `/robot/health` would never publish, and stale sensors would never be detected.

### Section 5: Sensor Callbacks (PATCH 6)

```python
def lidar_callback(self, msg):
    self.last_seen['lidar'] = time.monotonic()

def imu_callback(self, msg):
    self.last_seen['imu'] = time.monotonic()

def joint_callback(self, msg):
    self.last_seen['joint_states'] = time.monotonic()

def camera_callback(self, msg):
    self.last_seen['camera'] = time.monotonic()
```

- **What it does**: Each time a message arrives on a sensor topic, the matching callback records the current monotonic clock value.
- **Why `time.monotonic()` instead of `time.time()`**: `time.time()` can jump backward or forward if the operating system updates its clock (for example via NTP). `time.monotonic()` only ever moves forward, making it safe for measuring elapsed time and timeouts.
- **Why callbacks are kept very short**: Camera images and LiDAR scans arrive at high frequency. Recording only a timestamp keeps CPU usage low and avoids blocking the ROS 2 executor.

### Section 6: Freshness Check Helper (PATCH 7)

```python
def is_sensor_healthy(self, sensor_name, current_time, timeout):
    last_time = self.last_seen[sensor_name]

    if last_time is None:
        return False

    elapsed_time = current_time - last_time
    return elapsed_time <= timeout
```

- **What it does**: Checks one sensor at a time:
  1. If `last_time` is `None`, no message has ever arrived, so return `False`.
  2. Otherwise, calculate `elapsed_time = current_time - last_time`.
  3. Return `True` if `elapsed_time <= timeout` (`2.0` seconds), else `False`.
- **Why this helper is good design**: Instead of copying the same `if/else` math four times for four sensors, one helper function handles all of them cleanly.

### Section 7: Periodic Health Check and Publishing (PATCH 8)

```python
def check_sensor_health(self):
    current_time = time.monotonic()
    timeout = 2.0

    self.latest_report.lidar_healthy = self.is_sensor_healthy('lidar', current_time, timeout)
    self.latest_report.imu_healthy = self.is_sensor_healthy('imu', current_time, timeout)
    self.latest_report.joint_states_healthy = self.is_sensor_healthy('joint_states', current_time, timeout)
    self.latest_report.camera_healthy = self.is_sensor_healthy('camera', current_time, timeout)

    self.latest_report.overall_healthy = all([
        self.latest_report.lidar_healthy,
        self.latest_report.imu_healthy,
        self.latest_report.joint_states_healthy,
        self.latest_report.camera_healthy
    ])

    if self.latest_report.overall_healthy:
        self.latest_report.status_message = 'All sensors are healthy'
    else:
        self.latest_report.status_message = 'One or more sensors are unhealthy'

    self.latest_report.header.stamp = self.get_clock().now().to_msg()
    self.health_pub.publish(self.latest_report)
```

- **How data moves through it**:
  1. Takes one `current_time` snapshot so all four sensors are evaluated against the exact same instant.
  2. Evaluates all four sensors with a `2.0` second timeout.
  3. Uses Python's `all([...])` so `overall_healthy` is `True` only when every single sensor is `True`.
  4. Sets `status_message` to a human-readable summary.
  5. Stamps `header.stamp` using the ROS 2 node clock (`self.get_clock().now().to_msg()`).
  6. Publishes `self.latest_report` to `/robot/health`.

### Section 8: Service Callback and Main Loop (PATCH 9 & 10)

```python
def handle_health_request(self, request, response):
    response.report = self.latest_report
    self.get_logger().info('Health report requested by a client')
    return response
```

- **What it does**: Whenever a client calls `/get_robot_health`, ROS 2 calls this method, copies `self.latest_report` into `response.report`, logs the request, and sends `response` back.
- **Main function (`main`)**: Calls `rclpy.init()`, creates `SensorHealthMonitor()`, runs `rclpy.spin(node)` (which keeps processing callbacks, timers, and service requests until `Ctrl+C`), and cleans up with `destroy_node()` and `rclpy.shutdown()`.

---

## Part 3: Node 2 - `robot_health_reporter.py`

File: `src/robot_health_monitor/robot_health_monitor/robot_health_reporter.py`

```mermaid
flowchart LR
    N1["Node 1: sensor_health_monitor"] -->|"/robot/health (RobotHealth, 2 Hz)"| SUB["health_sub\n(depth 10)"]
    SUB --> CB["health_callback(msg)"]
    CB --> LOG["Formatted Terminal Report"]
```

```python
class RobotHealthReporter(Node):

    def __init__(self):
        super().__init__('robot_health_reporter')

        self.health_sub = self.create_subscription(
            RobotHealth,
            '/robot/health',
            self.health_callback,
            10
        )

        self.get_logger().info('Robot Health Reporter Started!')

    def health_callback(self, msg):
        self.get_logger().info(
            f'''
            ===== ROBOT HEALTH REPORT =====
            LiDAR       : {msg.lidar_healthy}
            IMU         : {msg.imu_healthy}
            Joint States: {msg.joint_states_healthy}
            Camera      : {msg.camera_healthy}
            Overall     : {msg.overall_healthy}
            Status      : {msg.status_message}
            ===============================
            '''
        )
```

- **What it does**: Subscribes to `/robot/health` and logs every incoming `RobotHealth` message in a clear human-readable block.
- **Why it is a separate node**: Separating monitoring (Node 1) from display (Node 2) follows ROS 2 modular design. Node 1 keeps working even if Node 2 is closed, and you can replace Node 2 later with a web UI, RViz panel, or file logger without changing Node 1.
- **Why Node 2 has no publisher**: Its only job is to read and display reports.

---

## Part 4: Node 3 - `robot_diagnostics.py`

File: `src/robot_health_monitor/robot_health_monitor/robot_diagnostics.py`

```mermaid
flowchart LR
    INIT["RobotDiagnostics\ncreate_client('/get_robot_health')"] --> WAIT["wait_for_service(1.0 s)"]
    WAIT --> REQ["call_async(GetRobotHealth.Request)"]
    REQ -->|"Request"| N1["Node 1: sensor_health_monitor"]
    N1 -->|"Response: RobotHealth report"| CB["response_callback(future)"]
    CB --> LOG["Formatted Diagnostic Summary"]
```

### Creating the Service Client

```python
class RobotDiagnostics(Node):

    def __init__(self):
        super().__init__('robot_diagnostics')

        self.health_client = self.create_client(
            GetRobotHealth,
            '/get_robot_health'
        )

        self.get_logger().info('Robot Diagnostics Started!')
```

- **What it does**: Creates a ROS 2 service client connected to `/get_robot_health` using the `GetRobotHealth` service type.

### Waiting for Service and Sending Asynchronous Request

```python
def request_health(self):
    while not self.health_client.wait_for_service(timeout_sec=1.0):
        self.get_logger().info('Waiting for Health Monitor Service...')

    request = GetRobotHealth.Request()
    future = self.health_client.call_async(request)
    future.add_done_callback(self.response_callback)
```

- **What it does**:
  1. Waits in 1-second steps until Node 1's `/get_robot_health` service is available.
  2. Creates an empty `GetRobotHealth.Request()`.
  3. Sends the request with `call_async(request)`, which returns a `Future` object.
  4. Registers `self.response_callback` to run automatically when the server's reply arrives.
- **Why `wait_for_service` is important**: If you start Node 3 before Node 1, `wait_for_service` prevents the client from failing immediately; it waits politely until Node 1 is ready.
- **Why `call_async` is used**: In `rclpy`, asynchronous service calls do not freeze the ROS 2 executor thread.

### Handling the Response

```python
def response_callback(self, future):
    try:
        response = future.result()
        report = response.report
        ...
```

- **What it does**: Extracts `response = future.result()`, reads `report = response.report`, converts each boolean into `"HEALTHY"` or `"UNHEALTHY"`, and logs the diagnostic summary.
- **Note on current implementation**: In `main()`, `rclpy.spin(node)` keeps running after `response_callback` prints the report until you press `Ctrl+C` (which is caught cleanly by `try/except KeyboardInterrupt`). Adding an automatic exit after the single response is noted in [future_improvements.md](../future_improvements.md).

---

## Part 5: Registering Executables in `setup.py`

File: `src/robot_health_monitor/setup.py`

```python
entry_points={
    'console_scripts': [
        'sensor_health_monitor = robot_health_monitor.sensor_health_monitor:main',
        'robot_health_reporter = robot_health_monitor.robot_health_reporter:main',
        'robot_diagnostics = robot_health_monitor.robot_diagnostics:main',
    ],
},
```

- **What it does**: Maps each `ros2 run` executable name to its Python `main()` function.
- **What happens if removed**: `ros2 run robot_health_monitor sensor_health_monitor` would fail with `No executable found`.

---

Next: [04 - Build and Run Guide](04-build-and-run.md)
