"""Publish ONE combined robot-state message at 10 Hz on /twin_state.

Every message is a JSON string with the wall-clock send time (t, in ms)
and the latest robot odometry (position, orientation, speeds), e.g.

  {"t": 1765700000123.4, "x": 0.12, "y": -0.40, "qx": 0, "qy": 0,
   "qz": 0.38, "qw": 0.92, "vx": 0.0, "wz": 0.0}

All four architectures (custom backend, rosbridge, MQTT and HTTP polling)
forward this exact string, so they all carry an identical payload.
The timestamp is taken at the moment of publishing, so end-to-end latency
is measured on the same message that carries the robot state.
"""
import json
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from nav_msgs.msg import Odometry


class TwinStatePublisher(Node):
    def __init__(self):
        super().__init__('twin_state_publisher')
        self.pub = self.create_publisher(String, '/twin_state', 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, 10)
        self.state = {"x": 0.0, "y": 0.0, "qx": 0.0, "qy": 0.0,
                      "qz": 0.0, "qw": 1.0, "vx": 0.0, "wz": 0.0}
        self.create_timer(0.1, self.publish_state)  # 10 times per second

    def on_odom(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self.state = {"x": round(p.x, 4), "y": round(p.y, 4),
                      "qx": round(q.x, 4), "qy": round(q.y, 4),
                      "qz": round(q.z, 4), "qw": round(q.w, 4),
                      "vx": round(msg.twist.twist.linear.x, 4),
                      "wz": round(msg.twist.twist.angular.z, 4)}

    def publish_state(self):
        payload = {"t": round(time.time() * 1000.0, 3)}  # send time, ms
        payload.update(self.state)
        msg = String()
        msg.data = json.dumps(payload, separators=(',', ':'))
        self.pub.publish(msg)


def main():
    rclpy.init()
    rclpy.spin(TwinStatePublisher())


if __name__ == '__main__':
    main()
