"""Tiny local IDOR lab: vulnerable, patched and shielded routes.

WARNING: lab only. X-User header auth and single-threaded HTTPServer
are local mocks, never production auth or serving patterns.

Fictional users and orders only. Run locally:
    python3 idor_lab.py
Then, in another terminal:
    curl -H "X-User: alice" http://127.0.0.1:8765/vulnerable/orders/8
    curl -H "X-User: alice" http://127.0.0.1:8765/orders/8
    curl -H "X-User: alice" http://127.0.0.1:8765/shielded/orders/8
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from collections import deque
from copy import deepcopy
import re

USERS = {"alice", "bob"}
ORDERS_BY_OWNER = {
    "alice": {7: {"id": 7, "owner": "alice", "item": "mechanical keyboard"}},
    "bob": {8: {"id": 8, "owner": "bob",
                "item": "noise-cancelling headphones"}},
}
ORDERS = {oid: o for owned in ORDERS_BY_OWNER.values()
          for oid, o in owned.items()}


def get_order_vulnerable(user, order_id):
    """Authenticated, but never authorized: any user reads any order."""
    if not isinstance(user, str) or user not in USERS:
        return 401, {"error": "unauthenticated"}
    if type(order_id) is not int:
        return 404, {"error": "not found"}
    order = ORDERS.get(order_id)
    if order is None:
        return 404, {"error": "not found"}
    return 200, deepcopy(order)


def get_order_fixed(user, order_id):
    """The fix: the server checks ownership on every request."""
    if not isinstance(user, str) or user not in USERS:
        return 401, {"error": "unauthenticated"}
    if type(order_id) is not int:
        return 404, {"error": "not found"}
    order = ORDERS.get(order_id)
    if order is None:
        return 404, {"error": "not found"}
    if order["owner"] != user:
        return 403, {"error": "forbidden"}
    return 200, deepcopy(order)


# --- Shielded version: defense as engineering, not as a patch ---------
# 1. Deny by default: no match in the owner's scope, no access.
# 2. Scoped lookup: the query itself is limited to the owner's objects,
#    so a stranger's order is indistinguishable from a missing one.
# 3. Audit trail: denied attempts are recorded, not silently dropped.

AUDIT_LOG = {user: deque(maxlen=1000) for user in USERS}
UNAUTH_LOG = deque(maxlen=1000)


def _find_order_for_owner(user, order_id):
    # True scoped lookup: a stranger's record is never fetched.
    return ORDERS_BY_OWNER.get(user, {}).get(order_id)


def get_order_shielded(user, order_id):
    if not isinstance(user, str) or user not in USERS:
        UNAUTH_LOG.append(("unauthenticated", repr(user)[:64], repr(order_id)[:64]))
        return 401, {"error": "unauthenticated"}
    if type(order_id) is not int:
        AUDIT_LOG[user].append(("denied_or_missing", user, repr(order_id)[:64]))
        return 404, {"error": "not found"}
    order = _find_order_for_owner(user, order_id)
    if order is None:
        AUDIT_LOG[user].append(("denied_or_missing", user, order_id))
        return 404, {"error": "not found"}
    return 200, deepcopy(order)


class Handler(BaseHTTPRequestHandler):
    server_version = "idor-lab"
    sys_version = ""

    def version_string(self):
        return "idor-lab"

    def _send(self, status, body, extra=None):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    _ROUTE = re.compile(r"/(?:(vulnerable|shielded)/)?orders/([^/?#;]+)")

    def do_GET(self):
        users = self.headers.get_all("X-User") or []
        if len(users) > 1:
            return self._send(400, {"error": "bad request"})
        user = users[0] if users else ""
        target = self.path.split("?", 1)[0]
        m = self._ROUTE.fullmatch(target)
        if not m:
            return self._send(404, {"error": "unknown route"})
        fn = {"vulnerable": get_order_vulnerable,
              "shielded": get_order_shielded}.get(m.group(1), get_order_fixed)
        raw = m.group(2)
        # Auth before id parsing: no pre-auth oracle.
        if user not in USERS:
            UNAUTH_LOG.append(("unauthenticated", repr(user)[:64],
                               repr(raw)[:64]))
            return self._send(401, {"error": "unauthenticated"})
        if not (raw.isascii() and raw.isdigit()
                and not raw.startswith("0") and len(raw) <= 18):
            if fn is get_order_shielded:
                AUDIT_LOG[user].append(
                    ("malformed_id", user, repr(raw)[:64]))
            return self._send(400, {"error": "bad request"})
        return self._send(*fn(user, int(raw)))

    def _method_not_allowed(self):
        self._send(405, {"error": "method not allowed"}, {"Allow": "GET"})

    do_POST = _method_not_allowed
    do_PUT = _method_not_allowed
    do_DELETE = _method_not_allowed
    do_PATCH = _method_not_allowed
    do_HEAD = _method_not_allowed
    do_OPTIONS = _method_not_allowed
    do_TRACE = _method_not_allowed
    do_CONNECT = _method_not_allowed

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("IDOR lab on http://127.0.0.1:8765 (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
