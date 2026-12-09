import json, statistics, sys, time
import websocket

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
THRESH = 0.005

def find_xy(o):
    found = {}
    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("x", "y") and isinstance(x, (int, float)) and k not in found:
                    found[k] = x
                else:
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(o)
    return (found["x"], found["y"]) if len(found) == 2 else None

ws = websocket.create_connection("ws://localhost:8080", timeout=2)

def next_pos(timeout_s):
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            m = json.loads(ws.recv())
        except websocket.WebSocketTimeoutException:
            continue
        if m.get("type") == "latency":
            continue
        xy = find_xy(m)
        if xy:
            return xy
    return None

first = next_pos(5)
if first is None:
    sys.exit("No position messages received from the backend - is Webots running?")
print("odometry seen, example start position:", first)

results = []
for i in range(N):
    time.sleep(2.0)
    start = next_pos(2)
    if start is None:
        print(f"trial {i+1}: no odometry"); continue
    ws.send(json.dumps({"type": "cmd", "lin": 0.15, "ang": 0.0}))
    t0 = time.time()
    moved = None
    while time.time() - t0 < 3:
        try:
            m = json.loads(ws.recv())
        except websocket.WebSocketTimeoutException:
            continue
        if m.get("type") == "latency":
            continue
        xy = find_xy(m)
        if xy and ((xy[0]-start[0])**2 + (xy[1]-start[1])**2) ** 0.5 > THRESH:
            moved = (time.time() - t0) * 1000
            break
    ws.send(json.dumps({"type": "cmd", "lin": 0.0, "ang": 0.0}))
    if moved is None:
        print(f"trial {i+1}: robot did not move within 3 s")
    else:
        results.append(moved)
        print(f"trial {i+1}: {moved:.0f} ms")

ws.close()
if results:
    r = sorted(results)
    p95 = r[min(len(r)-1, int(0.95*len(r)))]
    print(f"\nControl round trip (command -> visible movement), n={len(r)}")
    print(f"median {statistics.median(r):.0f} ms | p95 {p95:.0f} ms | min {r[0]:.0f} | max {r[-1]:.0f}")
    open("results/control_latency.csv", "w").write("trial_ms\n" + "\n".join(f"{x:.1f}" for x in results))
    print("saved results/control_latency.csv")
