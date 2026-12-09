p = "run_experiments.py"
s = open(p).read()

a = "import argparse, csv, json, os, subprocess, threading, time\n"
assert a in s
s = s.replace(a, "import argparse, csv, json, os, random, subprocess, threading, time\n")

b = '''        nxt += 0.1                       # poll every 100 ms, like the dashboard
        time.sleep(max(0, nxt - time.time()))
'''
assert b in s
s = s.replace(b, '''        # about every 100 ms, with a little random jitter so the polling
        # clock does not lock in step with the 10 Hz publisher
        time.sleep(0.1 + random.uniform(-0.02, 0.02))
''')

c = '''"type": "std_msgs/Float64"}))
'''
assert c in s
s = s.replace(c, '''"type": "std_msgs/Float64"}))
    # also subscribe to /odom, so rosbridge carries the same data as the
    # custom backend (which always forwards /latency_test and /odom)
    ws.send(json.dumps({"op": "subscribe", "topic": "/odom",
                        "type": "nav_msgs/Odometry"}))
''')

d = '''            if m.get("op") == "publish":
                out.append((time.time(), t - m["msg"]["data"]))'''
assert d in s
s = s.replace(d, '''            if m.get("op") == "publish" and m.get("topic") == "/latency_test":
                out.append((time.time(), t - m["msg"]["data"]))''')

open(p, "w").write(s)
print("patched OK")
