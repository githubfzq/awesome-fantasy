#!/usr/bin/env python3
"""Poll a long-running iphone_use setup job (pua_setup action=status).

Usage: python3 poll_job.py <job_id> [wait_seconds=30] [max_polls=8]

Reuses mcp_call.py next to this file. Stops at the first terminal state
(succeeded/failed) and prints the redacted log tail + next_steps.
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
MCP_CALL = os.path.join(HERE, "mcp_call.py")

JOB = sys.argv[1]
WAIT = int(sys.argv[2]) if len(sys.argv) > 2 else 30
MAXP = int(sys.argv[3]) if len(sys.argv) > 3 else 8

for i in range(MAXP):
    payload = json.dumps([["pua_setup", {"action": "status", "job_id": JOB, "wait_seconds": WAIT}]])
    r = subprocess.run([sys.executable, MCP_CALL, payload, str(WAIT + 30)],
                       capture_output=True, text=True)
    try:
        outer = json.loads(r.stdout.strip().splitlines()[0])
        inner = json.loads(outer["texts"][0])
    except Exception:
        print("poll", i, "raw:", r.stdout[:500], r.stderr[:300])
        time.sleep(2)
        continue
    job = (inner.get("jobs") or [{}])[0] if inner.get("jobs") else inner.get("job", {})
    svc = inner.get("service") or {}
    print(f"poll {i}: state={job.get('state')} service.ready={svc.get('ready')} "
          f"reachable={svc.get('reachable')} err={str(job.get('error',''))[:200]}", flush=True)
    if job.get("state") not in ("queued", "running"):
        print("LOG TAIL:\n" + str(job.get("log_tail") or "")[-1500:], flush=True)
        print("NEXT:", json.dumps(job.get("next_steps") or inner.get("next_steps") or [], ensure_ascii=False)[:1000])
        break
    time.sleep(1)
