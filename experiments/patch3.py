# patch3: several clients at once (--clients N), each in its own process
p = "run_experiments.py"
s = open(p).read()

a = "import argparse, csv, json, os, random, subprocess, threading, time\n"
assert a in s
s = s.replace(a, a + "import multiprocessing as mp\n")

b = "# ------------------------------------------------------------- resources\n"
assert b in s
s = s.replace(b, '''def _client_proc(arch, stop_at, q):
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

''' + b)

c = '    ap.add_argument("--archs", default="custom,rosbridge,mqtt,http")\n'
assert c in s
s = s.replace(c, c + '    ap.add_argument("--clients", type=int, default=1)\n')

d = '"repeats": a.repeats, "warmup_s": WARMUP_S,'
assert d in s
s = s.replace(d, '"repeats": a.repeats, "clients": a.clients, "warmup_s": WARMUP_S,')

e = "                CLIENTS[arch](time.time() + a.duration, out)\n"
assert e in s
s = s.replace(e, "                out = run_clients(arch, time.time() + a.duration, a.clients)\n")

f = "            t_start = out[0][0] + WARMUP_S\n"
assert f in s
s = s.replace(f, "            t_start = min(o[0] for o in out) + WARMUP_S\n")
open(p, "w").write(s)

q = "analyze.py"
t = open(q).read()
g = '    secs = meta["repeats"] * (meta["duration_s"] - meta["warmup_s"])\n'
assert g in t
t = t.replace(g, '    secs = meta["repeats"] * (meta["duration_s"] - meta["warmup_s"]) * meta.get("clients", 1)\n')
open(q, "w").write(t)
print("patch3 OK")
