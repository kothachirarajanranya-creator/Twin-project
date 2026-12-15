#!/bin/bash
# Starts everything the experiments need, in the background, with log files.
source /opt/ros/jazzy/setup.bash
LOGS="$HOME/twin-project/logs"
mkdir -p "$LOGS"
cd "$HOME/twin-project"

start() {            # start <name> <command...>
  name=$1; shift
  nohup "$@" > "$LOGS/$name.log" 2>&1 &
  echo "started $name (pid $!)"
}

start webots ros2 launch webots_ros2_turtlebot robot_launch.py
echo "waiting 25 s for Webots to load..."
sleep 25
start twinstate python3 "$HOME/twin-project/latency_test/twin_state_publisher.py"
start rosbridge ros2 launch rosbridge_server rosbridge_websocket_launch.xml
start http python3 "$HOME/twin-project/http_polling/http_server.py"
start mqtt python3 "$HOME/twin-project/mqtt/mqtt_bridge.py"
(cd "$HOME/twin-project/backend" && start backend node server.js)
sleep 6

echo
echo "---- check (all 7 lines should appear) ----"
for p in robot_launch twin_state_publisher rosbridge_websocket http_server mqtt_bridge "node server.js" mosquitto; do
  if pgrep -f "$p" > /dev/null; then echo "OK       $p"; else echo "MISSING  $p"; fi
done
echo
echo "backend log:"; tail -n 2 "$LOGS/backend.log"
