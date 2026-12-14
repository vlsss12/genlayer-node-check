"""Read-only GenLayer head comparison. No credentials or persistent state."""
import argparse
import http.client
import json
import re
import time
from urllib.parse import urlsplit


def compare(rows, limit=5):
    def result(status, code, **details):
        return {"status": status, "exit": code, **details}

    if len(rows) < 3 or any(len(r) != 5 or any(type(v) is not int or v < 0 for v in r)
                            for r in rows):
        return result("INVALID_SAMPLE", 3)
    local_id, ref_id, local, ref, health = zip(*rows)
    if set(local_id + ref_id) != {4221}:
        return result("CHECK_NETWORK", 3)
    if any(b < a for series in (local, ref) for a, b in zip(series, series[1:])):
        return result("HEAD_REGRESSION", 3)
    lag = [b - a for a, b in zip(local, ref)]
    details = dict(lag_blocks=lag, local_progress=local[-1]-local[0],
                   reference_progress=ref[-1]-ref[0], health_http=list(health))
    if not 200 <= health[-1] < 300:
        return result("HEALTH_HTTP_FAILURE", 2, **details)
    if ref[0] == ref[-1]:
        return result("NO_REFERENCE_PROGRESS", 3, **details)
    if lag[-1] < -limit:
        return result("REFERENCE_BEHIND", 3, **details)
    if local[0] == local[-1] and min(lag[-2:]) > limit:
        return result("LOCAL_STALL", 2, **details)
    if lag[-1] > limit:
        return result("CATCHING_UP" if lag[0] > lag[-1] else "LAGGING", 1, **details)
    if any(not 200 <= h < 300 for h in health) or max(lag) > limit:
        return result("RECOVERING", 1, **details)
    return result("WITHIN_LIMIT", 0, **details)


def request(url, method=None):
    p = urlsplit(url)
    if p.username is not None or p.query or p.fragment or not p.hostname:
        raise ValueError("Expected a public, credential-free endpoint")
    if p.scheme == "https":
        client = http.client.HTTPSConnection
    elif p.scheme == "http" and p.hostname in ("127.0.0.1", "::1", "localhost"):
        client = http.client.HTTPConnection
    else:
        raise ValueError("Require HTTPS or local HTTP")
    conn = client(p.hostname, p.port, timeout=5)
    try:
        if not method:
            conn.request("GET", p.path or "/")
            return conn.getresponse().status
        data = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=[]))
        conn.request("POST", p.path or "/", data, {"Content-Type": "application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            raise ValueError("RPC unavailable")
        body = json.loads(resp.read(65537))
        if body.get("id") != 1 or body.get("jsonrpc") != "2.0" or "error" in body:
            raise ValueError("Invalid response")
        value = body["result"]
        if not re.fullmatch(r"0x[0-9a-fA-F]{1,64}", value):
            raise ValueError("Invalid quantity")
        return int(value, 16)
    finally:
        conn.close()


def sample(local, reference, ops):
    return [request(local, "eth_chainId"), request(reference, "eth_chainId"),
            request(local, "eth_blockNumber"), request(reference, "eth_blockNumber"),
            request(ops)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay")
    parser.add_argument("--local")
    parser.add_argument("--reference")
    parser.add_argument("--ops", default="http://127.0.0.1:9153/health")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--interval", type=int, default=15)
    args = parser.parse_args()
    if args.limit < 0 or args.interval < 1:
        parser.error("Use a nonnegative limit and a positive interval")
    if args.replay:
        with open(args.replay) as file:
            rows = json.load(file)
    else:
        if not args.local or not args.reference or args.local == args.reference:
            parser.error("Supply distinct --local and --reference URLs or --replay")
        rows = []
        for i in range(3):
            if i:
                time.sleep(args.interval)
            rows.append(sample(args.local, args.reference, args.ops))
    report = compare(rows, args.limit)
    print(json.dumps(report))
    return report["exit"]


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
        print(json.dumps(dict(status="CHECK_INPUT_OR_ENDPOINT", exit=3)))
        raise SystemExit(3)
