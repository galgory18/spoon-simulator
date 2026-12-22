#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GenRank.com API v2 로컬 mock — scripts/fetch_genrank.py 오프라인 테스트용.

  python3 tests/mock_api.py --port 8799 --snapshot data/snapshot.json
  GENRANK_API_KEY=local-test-key python3 scripts/fetch_genrank.py --api-base http://127.0.0.1:8799/api/v2 --no-build

지원 경로 (Bearer 키 필요):
  GET /api/v2/runs?language=ko&weeks=8
  GET /api/v2/categories?language=ko&limit=1000
  GET /api/v2/categories/{key}/rankings?language=ko&limit=10
  GET /api/v2/categories/{key}/questions?language=ko&limit=12
"""
import argparse
import json
import os
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_state(snap):
    L = snap["langs"]["ko"]
    cats, by_key = [], {}
    for key in L.get("order", []):
        c = L["categories"][key]
        cats.append({
            "key": key, "name_ko": c["name"], "name_en": c.get("name_en", c["name"]),
            "level": 1, "geo_mode": "country", "parent_key": c.get("root"),
            "questions": c.get("questions_count", 0), "regional_questions": 0,
            "brands": c.get("brands", 0),
            "leaders": [{"name": n, "score": s} for n, s in c.get("leaders", [])],
        })
        by_key[key] = c
    return {"week": L.get("week"), "weeks": L.get("weeks"), "locale": L.get("locale"), "cats": cats, "by_key": by_key}


class Handler(BaseHTTPRequestHandler):
    state = None
    key = "local-test-key"

    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        qs = urllib.parse.parse_qs(u.query)
        if self.headers.get("Authorization") != "Bearer " + self.key:
            return self._send({"error": "no key", "code": "UNAUTHORIZED"}, 401)
        S = self.state
        if p == "/api/v2/runs":
            weeks = S.get("weeks") or [S["week"]]
            return self._send({"meta": {}, "runs": [
                {"week_start": w, "status": "completed", "scope": "national", "language": "ko"}
                for w in reversed(weeks)]})
        if p == "/api/v2/categories":
            return self._send({"meta": {}, "total": len(S["cats"]), "categories": S["cats"]})
        if p.startswith("/api/v2/categories/"):
            rest = p[len("/api/v2/categories/"):]
            if rest.endswith("/rankings"):
                key = urllib.parse.unquote(rest[:-len("/rankings")])
                c = S["by_key"].get(key)
                if not c:
                    return self._send({"error": "nf", "code": "NOT_FOUND"}, 404)
                limit = int(qs.get("limit", ["10"])[0])
                return self._send({"meta": {"edition": c.get("edition")}, "week_start": c.get("week"),
                                   "category": {"key": key},
                                   "rankings": [{"rank": r["rank"], "name": r["name"], "score": r["score"],
                                                 "slug": r["slug"], "id": r["slug"],
                                                 "previous_rank": r.get("previous_rank")}
                                                for r in c["rankings"][:limit]]})
            if rest.endswith("/questions"):
                key = urllib.parse.unquote(rest[:-len("/questions")])
                c = S["by_key"].get(key)
                if not c:
                    return self._send({"error": "nf", "code": "NOT_FOUND"}, 404)
                return self._send({"meta": {}, "questions": [
                    {"slug": x["slug"], "text": x["text"], "top": x.get("top", [])} for x in c.get("questions", [])]})
        return self._send({"error": "nf", "code": "NOT_FOUND"}, 404)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--snapshot", default=os.path.join(ROOT, "data", "snapshot.json"))
    ap.add_argument("--key", default="local-test-key")
    args = ap.parse_args()
    Handler.state = make_state(json.load(open(args.snapshot, encoding="utf-8")))
    Handler.key = args.key
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("mock GenRank API on http://127.0.0.1:%d/api/v2 (key=%s)" % (args.port, args.key), flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
