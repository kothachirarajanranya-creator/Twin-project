import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64
import paho.mqtt.client as mqtt

class MqttBridge(Node):
    def __init__(self):
        super().__init__('mqtt_bridge')
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.connect('localhost', 1883)
        self.client.loop_start()
        self.create_subscription(Float64, '/latency_test', self.callback, 10)

    def callback(self, msg):
        self.client.publish('latency_test', str(msg.data), qos=0)

def main():
    rclpy.init()
    rclpy.spin(MqttBridge())

if __name__ == '__main__':
    main()
