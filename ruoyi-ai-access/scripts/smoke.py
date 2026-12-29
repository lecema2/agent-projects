#!/usr/bin/env python3
"""Real HTTP smoke/fault stages. Use only a disposable service and test data.
The caller controls Redis pause/unpause; this script never stops a service itself.
"""
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

base = os.environ.get("KNOWLEDGE_URL", "http://127.0.0.1:" + os.environ.get("APP_PORT", "8080"))
alice = os.environ["ALICE_TOKEN"]
bob = os.environ["BOB_TOKEN"]
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, token, payload=None):
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode()
    request = urllib.request.Request(base + "/api/v1/libraries" + path, body, headers, method=method)
    try:
        with opener.open(request, timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print("PASS " + name, flush=True)


def search(library, token):
    return call("GET", f"/{library}/search?q=policy", token)


def setup(checkpoint):
    status, result = call("POST", "", alice, {"title": "Verification knowledge library"})
    check("create private library", status == 201)
    library = result["libraryId"]
    status, result = call("POST", f"/{library}/documents", alice,
                          {"title": "Demo", "content": "policy evidence", "expectedRevision": 1})
    check("document committed", status == 201 and result["revision"] == 2)
    status, result = call("PATCH", f"/{library}/sharing", alice,
                          {"shared": True, "expectedRevision": 2})
    check("grant sharing", status == 200 and result["revision"] == 3)
    status, result = search(library, bob)
    check("authorized first search", status == 200 and len(result["documents"]) == 1 and not result["cacheHit"])
    status, result = search(library, bob)
    check("actual Redis cache hit", status == 200 and result["cacheHit"])
    checkpoint.write_text(json.dumps({"libraryId": library, "revision": 3}))


def fallback(checkpoint):
    library = json.loads(checkpoint.read_text())["libraryId"]
    status, result = search(library, bob)
    check("Redis unavailable: authorized request falls back to MySQL", status == 200 and
          len(result["documents"]) == 1 and not result["cacheHit"])
    status, result = call("PATCH", f"/{library}/sharing", alice,
                          {"shared": False, "expectedRevision": 3})
    check("revocation commits while Redis unavailable", status == 200 and result["revision"] == 4)
    check("revoked user denied while Redis unavailable", search(library, bob)[0] == 404)


def recover(checkpoint):
    library = json.loads(checkpoint.read_text())["libraryId"]
    check("revoked user denied after Redis recovers", search(library, bob)[0] == 404)
    status, result = search(library, alice)
    check("owner still reads committed revision", status == 200 and result["revision"] == 4 and
          len(result["documents"]) == 1)
    status, result = search(library, alice)
    check("cache populated again after Redis recovery", status == 200 and result["cacheHit"])


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"setup", "fallback", "recover"}:
        raise SystemExit("Usage: python scripts/smoke.py setup|fallback|recover checkpoint.json")
    {"setup": setup, "fallback": fallback, "recover": recover}[sys.argv[1]](pathlib.Path(sys.argv[2]))
