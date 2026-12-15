"""HTTP polling baseline (architecture D).

Keeps the latest /twin_state message and returns it UNCHANGED from
GET /latest, so HTTP polling carries exactly the same payload (timestamp +
odometry) as the other three architectures.
"""
import threading

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from flask import Flask, Response

latest_state = '{}'


class HttpBridgeNode(Node):
    def __init__(self):
        super().__init__('http_bridge_node')
        self.create_subscription(String, '/twin_state', self.listener_callback, 10)

    def listener_callback(self, msg):
        global latest_state
        latest_state = msg.data


app = Flask(__name__)


@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    return response


@app.route('/latest')
def latest():
    return Response(latest_state, mimetype='application/json')


def run_flask():
    app.run(host='0.0.0.0', port=5000)


def main():
    rclpy.init()
    node = HttpBridgeNode()
    threading.Thread(target=run_flask, daemon=True).start()
    rclpy.spin(node)


if __name__ == '__main__':
    main()
