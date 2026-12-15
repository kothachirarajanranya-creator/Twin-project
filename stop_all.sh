#!/bin/bash
for p in timestamp_publisher twin_state_publisher rosbridge http_server mqtt_bridge "node server.js" robot_launch webots; do
  pkill -f "$p" && echo "stopped $p"
done
echo "done (mosquitto is a system service and keeps running; that is fine)"
