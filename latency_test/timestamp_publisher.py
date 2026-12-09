import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64
import time

class TimestampPublisher(Node):
    def __init__(self):
        super().__init__('timestamp_publisher')
        self.publisher_ = self.create_publisher(Float64, '/latency_test', 10)
        self.timer = self.create_timer(0.1, self.timer_callback)  # 10 times per second

    def timer_callback(self):
        msg = Float64()
        msg.data = time.time() * 1000.0  # current real time in milliseconds
        self.publisher_.publish(msg)

def main():
    rclpy.init()
    node = TimestampPublisher()
    rclpy.spin(node)

if __name__ == '__main__':
    main()
