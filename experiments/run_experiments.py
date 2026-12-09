#!/usr/bin/env python3
"""Run the latency + CPU/memory experiment for all four architectures.

Usage:  python3 run_experiments.py --label baseline --duration 60 --repeats 3
Needs: timestamp_publisher.py running, plus the server for each architecture.
"""
import argparse, csv, json, os, random, subprocess, threading, time
import multiprocessing as mp
import psutil

WARMUP_S = 3          # samples in the first seconds are thrown away
PATTERNS = {          # which processes belong to which architecture
    "custom":   ["server.js"],
    "rosbridge": ["rosbridge_websocket"],
    "mqtt":     ["mqtt_bridge.py", "mosquitto"],
    "http":     ["http_server.py"],
}

def now_ms():
    return time.time() * 1000.0

# ---------------------------------------------------------------- clients
def run_custom(stop_at, out):
    import websocket
    ws = websocket.create_connection("ws://localhost:8080", timeout=5)
    try:
        while time.time() < stop_at:
            try:
                raw = ws.recv()
            except websocket.WebSocketTimeoutException:
                continue
            t = now_ms()
            m = json.loads(raw)
            if m.get("type") == "latency":
                out.append((time.time(), t - m["t"]))
    finally:
        ws.close()

def run_rosbridge(stop_at, out):
    import websocket
    ws = websocket.create_connection("ws://localhost:9090", timeout=5)
    ws.send(json.dumps({"op": "subscribe", "topic": "/latency_test",
                        "type": "std_msgs/Float64"}))
    # also subscribe to /odom, so rosbridge carries the same data as the
    # custom backend (which always forwards /latency_test and /odom)
    ws.send(json.dumps({"op": "subscribe", "topic": "/odom",
                        "type": "nav_msgs/Odometry"}))
    try:
        while time.time() < stop_at:
            try:
                raw = ws.recv()
            except websocket.WebSocketTimeoutException:
                continue
            t = now_ms()
            m = json.loads(raw)
            if m.get("op") == "publish" and m.get("topic") == "/latency_test":
                out.append((time.time(), t - m["msg"]["data"]))
    finally:
        ws.close()

def _first_number(payload):
    text = payload.decode() if isinstance(payload, bytes) else str(payload)
    try:
        v = json.loads(text)
    except ValueError:
        return float(text)
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dict):
        for k in ("data", "t", "timestamp", "ts"):
            if k in v and isinstance(v[k], (int, float)):
                return float(v[k])
        for val in v.values():
            if isinstance(val, (int, float)):
                return float(val)
    raise ValueError("cannot read timestamp from MQTT payload: %r" % text)

def run_mqtt(stop_at, out):
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, transport="websockets")
    def on_connect(client, userdata, flags, rc, props=None):
        client.subscribe("latency_test", qos=0)
    def on_message(client, userdata, msg):
        t = now_ms()
        try:
            out.append((time.time(), t - _first_number(msg.payload)))
        except ValueError as e:
            print("  !", e)
    c.on_connect, c.on_message = on_connect, on_message
    c.connect("localhost", 9001)
    c.loop_start()
    try:
        while time.time() < stop_at:
            time.sleep(0.2)
    finally:
        c.loop_stop()
        c.disconnect()

HTTP_URL = "http://localhost:5000/latest"
def run_http(stop_at, out):
    import requests
    s = requests.Session()
    nxt = time.time()
    while time.time() < stop_at:
        try:
            r = s.get(HTTP_URL, timeout=2)
            t = now_ms()
            j = r.json()
        except requests.RequestException:
            out.append((time.time(), None))      # a failed poll
            time.sleep(0.1)
            continue
        # robot timestamp = the smallest epoch-ms number in the reply
        # (server time is taken later, so it is larger)
        cands = [v for v in j.values()
                 if isinstance(v, (int, float)) and v > 1e11]
        if cands:
            out.append((time.time(), t - min(cands)))
        # about every 100 ms, with a little random jitter so the polling
        # clock does not lock in step with the 10 Hz publisher
        time.sleep(0.1 + random.uniform(-0.02, 0.02))

CLIENTS = {"custom": run_custom, "rosbridge": run_rosbridge,
           "mqtt": run_mqtt, "http": run_http}

def _client_proc(arch, stop_at, q):
    out = []
    try:
        CLIENTS[arch](stop_at, out)
    except Exception as e:
        print(f"  ! one client failed: {type(e).__name__}: {e}")
    q.put(out)

def run_clients(arch, stop_at, n):
    """Run n clients at the same time, each in its own process."""
    if n == 1:
        out = []
        CLIENTS[arch](stop_at, out)
        return out
    q = mp.Queue()
    procs = [mp.Process(target=_client_proc, args=(arch, stop_at, q))
             for _ in range(n)]
    for pr in procs:
        pr.start()
    merged = []
    for _ in procs:
        merged.extend(q.get())
    for pr in procs:
        pr.join()
    return merged

# ------------------------------------------------------------- resources
def find_procs(arch):
    found = []
    for p in psutil.process_iter(["name", "cmdline"]):
        text = (p.info["name"] or "") + " " + " ".join(p.info["cmdline"] or [])
        if any(pat in text for pat in PATTERNS[arch]):
            found.append(p)
    return found

class Sampler(threading.Thread):
    def __init__(self, arch):
        super().__init__(daemon=True)
        self.procs = find_procs(arch)
        self.rows, self.stop = [], threading.Event()
        for p in self.procs:
            try: p.cpu_percent(None)
            except psutil.Error: pass
    def run(self):
        t0 = time.time()
        while not self.stop.wait(1.0):
            cpu = rss = 0.0
            for p in self.procs:
                try:
                    cpu += p.cpu_percent(None)
                    rss += p.memory_info().rss
                except psutil.Error:
                    pass
            self.rows.append((round(time.time() - t0, 1), cpu, rss / 1e6))

# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="baseline")
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--archs", default="custom,rosbridge,mqtt,http")
    ap.add_argument("--clients", type=int, default=1)
    a = ap.parse_args()
    archs = a.archs.split(",")
    os.makedirs("results", exist_ok=True)

    try:
        tc = subprocess.run(["tc", "qdisc", "show", "dev", "lo"],
                            capture_output=True, text=True).stdout.strip()
    except OSError:
        tc = "tc not available"
    with open(f"results/{a.label}_meta.json", "w") as f:
        json.dump({"label": a.label, "duration_s": a.duration,
                   "repeats": a.repeats, "clients": a.clients, "warmup_s": WARMUP_S,
                   "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "tc_qdisc_lo": tc, "http_url": HTTP_URL}, f, indent=2)

    samples_f = open(f"results/{a.label}_samples.csv", "w", newline="")
    res_f = open(f"results/{a.label}_resources.csv", "w", newline="")
    sw, rw = csv.writer(samples_f), csv.writer(res_f)
    fail_f = open(f"results/{a.label}_failures.csv", "w", newline="")
    fw = csv.writer(fail_f)
    fw.writerow(["arch", "rep", "ok_samples", "failed_polls"])
    sw.writerow(["arch", "rep", "latency_ms"])
    rw.writerow(["arch", "rep", "t_s", "cpu_percent", "rss_mb"])

    for rep in range(1, a.repeats + 1):
        for arch in archs:
            print(f"[{a.label}] run {rep}/{a.repeats}  {arch}  ({a.duration}s) ...")
            out = []
            sampler = Sampler(arch)
            if not sampler.procs:
                print(f"  ! no process found for {arch}: is its server running?")
            sampler.start()
            try:
                out = run_clients(arch, time.time() + a.duration, a.clients)
            except Exception as e:
                print(f"  ! {arch} failed: {type(e).__name__}: {e}")
                print("    Is that server running? Skipping.")
            sampler.stop.set(); sampler.join()
            if not out:
                continue
            t_start = min(o[0] for o in out) + WARMUP_S
            kept = [lat for (ts, lat) in out if ts >= t_start and lat is not None]
            failed = sum(1 for (ts, lat) in out if ts >= t_start and lat is None)
            fw.writerow([arch, rep, len(kept), failed])
            fail_f.flush()
            if failed:
                print(f"  ({failed} failed polls)")
            if not kept:
                continue
            for lat in kept:
                sw.writerow([arch, rep, round(lat, 4)])
            for row in (sampler.rows if sampler.procs else []):
                if row[0] >= WARMUP_S:
                    rw.writerow([arch, rep, *row])
            samples_f.flush(); res_f.flush()
            print(f"  kept {len(kept)} samples, median "
                  f"{sorted(kept)[len(kept)//2]:.2f} ms")
    samples_f.close(); res_f.close()
    print("Done. Now run:  python3 analyze.py --label", a.label)

if __name__ == "__main__":
    main()
