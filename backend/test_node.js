const rclnodejs = require('rclnodejs');

rclnodejs.init().then(() => {
  const node = rclnodejs.createNode('node_test');
  let n = 0;
  node.createSubscription('std_msgs/msg/Float64', '/latency_test', (msg) => {
    n++;
    if (n % 10 === 0) {
      console.log('received', n, '- latency ms:', (Date.now() - msg.data).toFixed(2));
    }
  });
  rclnodejs.spin(node);
});
