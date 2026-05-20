import hashlib, requests, sys

URL = "https://challenge.rectanglehq.com"
APP_KEY = "FDE-CHALLENGE-01"
NAME = "Sai Malkireddy"
EMAIL = "malkireddysai@email.com"

HEAD = {"X-Application-Key": APP_KEY, "Content-Type": "application/json"}
payload = {"name": NAME, "email": EMAIL}

def sha(algo: str, s: str) -> str:
    b = s.encode("utf-8")
    if algo == "sha256": return hashlib.sha256(b).hexdigest()
    if algo == "sha1":   return hashlib.sha1(b).hexdigest()
    if algo == "md5":    return hashlib.md5(b).hexdigest()
    if algo == "sha512": return hashlib.sha512(b).hexdigest()
    raise ValueError(algo)

def stage1():
    r = requests.post(URL + "/reset", headers=HEAD, json=payload)
    r = requests.post(URL, headers=HEAD, json=payload)
    req_id = r.headers.get("X-Request-Id") or r.headers.get("x-request-id")
    print("Stage-1 body:", r.text)
    print("X-Request-Id (from Stage-1):", repr(req_id))
    if not req_id:
        print("No X-Request-Id in Stage-1 response; aborting.")
        sys.exit(1)
    return req_id

def try_once(key: str, req_id_for_header: str):
    h2 = {**HEAD, "X-Idempotency-Key": key}
    # include X-Request-Id header too (harmless if ignored)
    if req_id_for_header:
        h2["X-Request-Id"] = req_id_for_header
    r2 = requests.post(URL, headers=h2, json=payload)
    print("→ Response:", r2.text)
    try:
        js = r2.json()
    except Exception:
        js = {}
    # return response + any X-Request-Id from THIS response (some servers rotate ids per request)
    rid2 = r2.headers.get("X-Request-Id") or r2.headers.get("x-request-id")
    return js, rid2

req_id = stage1()

# Candidates for the EXACT string to hash:
messages = [
    f"{EMAIL}:{req_id}",          # spec interpretation 1
    f"email:{req_id}",            # literal 'email' prefix
    f"{req_id}:{EMAIL}",          # reversed
    f"email:x-request-id",        # literal field names only
    f"{EMAIL}:{req_id.replace('-', '')}",  # dashless UUID
    f"email:{req_id.replace('-', '')}",
]

algos = ["sha256", "sha1", "md5", "sha512"]

print("\nTrying Stage-1 interpretations...")
for msg in messages:
    for algo in algos:
        key = sha(algo, msg)
        print(f"Trying {algo} over {repr(msg)} -> {key}")
        js, rid2 = try_once(key, req_id_for_header=req_id)
        if js.get("ok") and js.get("stage", 1) > 1:
            print(f"✅ Advanced using {algo} over {repr(msg)}")
            sys.exit(0)

# If still not advanced, try using the X-Request-Id from the failure response itself.
print("\nNo luck yet. Trying with Stage-2 response's X-Request-Id (if present)...")
_, rid2_probe = try_once("probe", req_id_for_header="")  # will fail but may give us a fresh X-Request-Id
if rid2_probe:
    print("Stage-2 response X-Request-Id:", repr(rid2_probe))
    # Rebuild candidate messages using rid2_probe:
    messages2 = [
        f"{EMAIL}:{rid2_probe}",
        f"email:{rid2_probe}",
        f"{rid2_probe}:{EMAIL}",
        f"email:x-request-id",
        f"{EMAIL}:{rid2_probe.replace('-', '')}",
        f"email:{rid2_probe.replace('-', '')}",
    ]
    for msg in messages2:
        for algo in algos:
            key = sha(algo, msg)
            print(f"Trying {algo} over {repr(msg)} -> {key}")
            js, _ = try_once(key, req_id_for_header=rid2_probe)
            if js.get("ok") and js.get("stage", 1) > 1:
                print(f"✅ Advanced using {algo} over {repr(msg)} w/ Stage-2 X-Request-Id")
                sys.exit(0)

print("\nStill mismatching. Paste the latest two lines that show:")
print("- X-Request-Id (from Stage-1): '...'\n- and the exact 'Trying ... over ... -> ...' line that got closest.")
