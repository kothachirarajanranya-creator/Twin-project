"""MQTT baseline (architecture C): forwards /twin_state to the MQTT broker.

The JSON string from /twin_state (timestamp + odometry) is published
unchanged on the MQTT topic 'twin_state', so MQTT carries exactly the same
payload as the other three architectures.
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import paho.mqtt.client as mqtt


class MqttBridge(Node):
    def __init__(self):
        super().__init__('mqtt_bridge')
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.connect('localhost', 1883)
        self.client.loop_start()
        self.create_subscription(String, '/twin_state', self.callback, 10)

    def callback(self, msg):
        self.client.publish('twin_state', msg.data, qos=0)


def main():
    rclpy.init()
    rclpy.spin(MqttBridge())


if __name__ == '__main__':
    main()
