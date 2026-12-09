const rclnodejs = require('rclnodejs');
const { WebSocketServer } = require('ws');

const wss = new WebSocketServer({ port: 8080 });
function broadcast(obj) {
  const payload = JSON.stringify(obj);
  wss.clients.forEach((c) => { if (c.readyState === 1) c.send(payload); });
}

rclnodejs.init().then(() => {
  const node = rclnodejs.createNode('twin_backend');

  node.createSubscription('std_msgs/msg/Float64', '/latency_test', (msg) => {
    broadcast({ type: 'latency', t: msg.data });
  });
  node.createSubscription('nav_msgs/msg/Odometry', '/odom', (msg) => {
    const p = msg.pose.pose.position, q = msg.pose.pose.orientation;
    broadcast({ type: 'odom', x: p.x, y: p.y, qx: q.x, qy: q.y, qz: q.z, qw: q.w });
  });

  const cmdPub = node.createPublisher('geometry_msgs/msg/TwistStamped', '/cmd_vel');
  function sendCmd(lin, ang) {
    cmdPub.publish({
      header: { stamp: { sec: 0, nanosec: 0 }, frame_id: '' },
      twist: { linear: { x: lin, y: 0, z: 0 }, angular: { x: 0, y: 0, z: ang } },
    });
  }

  wss.on('connection', (ws) => {
    ws.on('message', (data) => {
      try {
        const m = JSON.parse(data.toString());
        if (m.type === 'cmd') {
          const lin = Math.max(-0.2, Math.min(0.2, Number(m.lin) || 0));
          const ang = Math.max(-1.0, Math.min(1.0, Number(m.ang) || 0));
          sendCmd(lin, ang);
        }
      } catch (e) { console.error('bad message', e.message); }
    });
  });

  rclnodejs.spin(node);
  console.log('Backend listening on ws://localhost:8080');
});
