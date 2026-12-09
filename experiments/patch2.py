# patch2: count failed HTTP polls instead of stopping; add updates-per-second column
p = "run_experiments.py"
s = open(p).read()

a = '''        r = s.get(HTTP_URL, timeout=2)
        t = now_ms()
        j = r.json()
'''
assert a in s
s = s.replace(a, '''        try:
            r = s.get(HTTP_URL, timeout=2)
            t = now_ms()
            j = r.json()
        except requests.RequestException:
            out.append((time.time(), None))      # a failed poll
            time.sleep(0.1)
            continue
''')

b = "    sw, rw = csv.writer(samples_f), csv.writer(res_f)\n"
assert b in s
s = s.replace(b, b + '''    fail_f = open(f"results/{a.label}_failures.csv", "w", newline="")
    fw = csv.writer(fail_f)
    fw.writerow(["arch", "rep", "ok_samples", "failed_polls"])
''')

c = '''            kept = [lat for (ts, lat) in out if ts >= t_start]
'''
assert c in s
s = s.replace(c, '''            kept = [lat for (ts, lat) in out if ts >= t_start and lat is not None]
            failed = sum(1 for (ts, lat) in out if ts >= t_start and lat is None)
            fw.writerow([arch, rep, len(kept), failed])
            fail_f.flush()
            if failed:
                print(f"  ({failed} failed polls)")
            if not kept:
                continue
''')
open(p, "w").write(s)

q = "analyze.py"
t = open(q).read()
d = "rows = []\nfor x in archs:\n"
assert d in t
t = t.replace(d, '''import json
try:
    meta = json.load(open(f"results/{a.label}_meta.json"))
    secs = meta["repeats"] * (meta["duration_s"] - meta["warmup_s"])
except Exception:
    secs = None
rows = []
for x in archs:
''')
e = '"Architecture": NAMES[x], "n": len(s),\n'
assert e in t
t = t.replace(e, '''"Architecture": NAMES[x], "n": len(s),
        "updates_per_s": round(len(s) / secs, 1) if secs else "",
''')
open(q, "w").write(t)
print("patch2 OK")
