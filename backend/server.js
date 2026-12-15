const rclnodejs = require('rclnodejs');
const { WebSocketServer } = require('ws');

// Custom backend (architecture A).
// It forwards the combined /twin_state message (timestamp + odometry) to every
// browser client UNCHANGED, so it carries exactly the same payload as the
// rosbridge, MQTT and HTTP polling baselines. It also receives control
// commands from the dashboard and publishes them on /cmd_vel.
//
// FORWARD_ODOM=1 node server.js  additionally forwards raw /odom messages at
// their full rate. Use this ONLY for the command-to-movement test
// (control_latency.py), never for the latency experiments.

const wss = new WebSocketServer({ port: 8080 });
function broadcastRaw(text) {
  wss.clients.forEach((c) => { if (c.readyState === 1) c.send(text); });
}

rclnodejs.init().then(() => {
  const node = rclnodejs.createNode('twin_backend');

  node.createSubscription('std_msgs/msg/String', '/twin_state', (msg) => {
    broadcastRaw(msg.data);
  });

  if (process.env.FORWARD_ODOM === '1') {
    node.createSubscription('nav_msgs/msg/Odometry', '/odom', (msg) => {
      const p = msg.pose.pose.position, q = msg.pose.pose.orientation;
      broadcastRaw(JSON.stringify({ type: 'odom', x: p.x, y: p.y, qx: q.x, qy: q.y, qz: q.z, qw: q.w }));
    });
    console.log('FORWARD_ODOM=1: also forwarding raw /odom (control test only)');
  }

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
  console.log('Backend listening on ws://localhost:8080 (forwarding /twin_state)');
});
