#!/bin/bash
# Add artificial network delay/loss ONLY to the traffic between the robot-side
# servers and the remote client (ports 8080 custom, 9090 rosbridge,
# 9001 MQTT-over-WebSocket, 5000 HTTP). Run with sudo.
#   sudo ./netem.sh on 20ms 0%     delay 20 ms each way, no loss
#   sudo ./netem.sh on 0ms 2%      no delay, 2% packet loss
#   sudo ./netem.sh off            remove everything
DEV=lo
tc qdisc del dev $DEV root 2>/dev/null
if [ "$1" != "on" ]; then echo "netem OFF"; tc qdisc show dev $DEV; exit 0; fi
DELAY=${2:-0ms}; LOSS=${3:-0%}
tc qdisc add dev $DEV root handle 1: prio bands 4 || exit 1
tc qdisc add dev $DEV parent 1:4 handle 40: netem delay $DELAY loss $LOSS || exit 1
for P in 8080 9090 9001 5000; do
  for D in dport sport; do
    tc filter add dev $DEV protocol ip   parent 1: prio 1 u32 match ip  $D $P 0xffff flowid 1:4
    tc filter add dev $DEV protocol ipv6 parent 1: prio 2 u32 match ip6 $D $P 0xffff flowid 1:4
  done
done
echo "netem ON: delay=$DELAY loss=$LOSS on ports 8080 9090 9001 5000"
tc qdisc show dev $DEV
