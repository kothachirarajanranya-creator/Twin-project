import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64
from flask import Flask, jsonify
import threading
import time

latest_timestamp = None

class HttpBridgeNode(Node):
    def __init__(self):
        super().__init__('http_bridge_node')
        self.subscription = self.create_subscription(
            Float64, '/latency_test', self.listener_callback, 10)

    def listener_callback(self, msg):
        global latest_timestamp
        latest_timestamp = msg.data

app = Flask(__name__)

@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    return response

@app.route('/latest')
def latest():
    return jsonify({
        'sent_time': latest_timestamp,
        'server_time': time.time() * 1000.0
    })

def run_flask():
    app.run(host='0.0.0.0', port=5000)

def main():
    rclpy.init()
    node = HttpBridgeNode()
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    rclpy.spin(node)

if __name__ == '__main__':
    main()
