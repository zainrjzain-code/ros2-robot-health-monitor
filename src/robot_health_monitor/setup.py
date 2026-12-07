from setuptools import find_packages, setup

package_name = 'robot_health_monitor'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='robot developer',
    maintainer_email='zainrjzain-code@users.noreply.github.com',
    description='ROS 2 sensor health monitoring, reporting, and diagnostic nodes for a simulated mobile robot',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'sensor_health_monitor = robot_health_monitor.sensor_health_monitor:main',
            'robot_health_reporter = robot_health_monitor.robot_health_reporter:main',
            'robot_diagnostics = robot_health_monitor.robot_diagnostics:main',
        ],
    },
)
