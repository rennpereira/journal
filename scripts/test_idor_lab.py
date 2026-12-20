import unittest
from idor_lab import (
    AUDIT_LOG,
    get_order_fixed,
    get_order_shielded,
    get_order_vulnerable,
)


class TestIdorLab(unittest.TestCase):
    def test_vulnerable_route_leaks_other_users_order(self):
        status, body = get_order_vulnerable("alice", 8)
        self.assertEqual(status, 200)
        self.assertEqual(body["owner"], "bob")

    def test_fixed_route_allows_owner(self):
        status, body = get_order_fixed("alice", 7)
        self.assertEqual(status, 200)
        self.assertEqual(body["owner"], "alice")

    def test_fixed_route_forbids_stranger(self):
        status, _ = get_order_fixed("alice", 8)
        self.assertEqual(status, 403)

    def test_fixed_route_rejects_unauthenticated(self):
        status, _ = get_order_fixed("mallory", 7)
        self.assertEqual(status, 401)

    def test_fixed_route_unknown_order(self):
        status, _ = get_order_fixed("alice", 999)
        self.assertEqual(status, 404)

    def test_shielded_stranger_looks_like_missing(self):
        stranger_status, stranger_body = get_order_shielded("alice", 8)
        missing_status, missing_body = get_order_shielded("alice", 999)
        self.assertEqual(stranger_status, 404)
        self.assertEqual((stranger_status, stranger_body),
                         (missing_status, missing_body))

    def test_shielded_owner_still_works_and_denial_is_audited(self):
        for log in AUDIT_LOG.values(): log.clear()
        status, body = get_order_shielded("alice", 7)
        self.assertEqual(status, 200)
        self.assertEqual(body["owner"], "alice")
        get_order_shielded("alice", 8)
        self.assertIn(("denied_or_missing", "alice", 8), AUDIT_LOG["alice"])


if __name__ == "__main__":
    unittest.main()


import http.client
import threading
from http.server import HTTPServer
from idor_lab import Handler


class TestHttpLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _request(self, method, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            conn.request(method, path, headers=headers or {})
            resp = conn.getresponse()
            return resp.status, dict(resp.getheaders()), resp.read()
        finally:
            conn.close()

    def test_unauthenticated_malformed_id_is_401_not_400(self):
        status, _, _ = self._request("GET", "/shielded/orders/notanint")
        self.assertEqual(status, 401)

    def test_extra_segments_and_double_slashes_rejected(self):
        for path in ("/shielded/orders/7/extra", "/orders/7/delete",
                     "//shielded///orders//7"):
            status, _, _ = self._request("GET", path, {"X-User": "alice"})
            self.assertEqual(status, 404, path)

    def test_query_string_and_strict_ids(self):
        status, headers, _ = self._request(
            "GET", "/shielded/orders/7?format=json", {"X-User": "alice"})
        self.assertEqual(status, 200)
        self.assertIn("no-store", headers.get("Cache-Control", ""))
        for bad in ("+7", "007", "0_7", "-7", "9" * 100):
            status, _, _ = self._request(
                "GET", f"/shielded/orders/{bad}", {"X-User": "alice"})
            self.assertEqual(status, 400, bad)

    def test_duplicate_user_header_and_non_get_rejected(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            conn.putrequest("GET", "/shielded/orders/7")
            conn.putheader("X-User", "alice")
            conn.putheader("X-User", "bob")
            conn.endheaders()
            resp = conn.getresponse()
            resp.read()
            self.assertEqual(resp.status, 400)
        finally:
            conn.close()
        status, _, _ = self._request("POST", "/shielded/orders/7",
                                     {"X-User": "alice"})
        self.assertEqual(status, 405)

    def test_type_confusion_rejected(self):
        for bad_id in (7.0, True, "7", None, [7]):
            self.assertEqual(get_order_shielded("alice", bad_id)[0], 404)
        self.assertEqual(get_order_shielded(["alice"], 7)[0], 401)

    def test_strict_path_shape_and_other_verbs(self):
        for path in ("/shielded/orders/7/", "/shielded/orders/7#frag",
                     "http://evil.com/shielded/orders/7"):
            status, _, _ = self._request("GET", path, {"X-User": "alice"})
            self.assertEqual(status, 404, path)
        for method in ("HEAD", "OPTIONS", "TRACE"):
            status, headers, _ = self._request(
                method, "/shielded/orders/7", {"X-User": "alice"})
            self.assertEqual(status, 405, method)
            self.assertEqual(headers.get("Allow"), "GET")


    def _req(self, path, user="alice"):
        status, headers, body = self._request("GET", path, {"X-User": user})
        return status, {k: v for k, v in headers.items() if k != "Date"}, body

    def test_http_stranger_equals_missing(self):
        self.assertEqual(self._req("/shielded/orders/8"),
                         self._req("/shielded/orders/999"))
        self.assertEqual(self._req("/shielded/orders/8")[0], 404)

    def test_http_three_routes_three_answers(self):
        self.assertEqual(self._req("/vulnerable/orders/8")[0], 200)
        self.assertEqual(self._req("/orders/8")[0], 403)
        self.assertEqual(self._req("/shielded/orders/8")[0], 404)

    def test_audit_survives_other_users_noise(self):
        for log in AUDIT_LOG.values(): log.clear()
        get_order_shielded("alice", 8)
        for i in range(1000):
            get_order_shielded("bob", 5000 + i)
        self.assertIn(("denied_or_missing", "alice", 8), AUDIT_LOG["alice"])

    def test_malformed_id_is_audited(self):
        for log in AUDIT_LOG.values(): log.clear()
        self._req("/shielded/orders/007")
        self.assertTrue(len(AUDIT_LOG["alice"]) >= 1)

    def test_id_length_boundary(self):
        self.assertEqual(self._req("/shielded/orders/" + "9" * 18)[0], 404)
        self.assertEqual(self._req("/shielded/orders/" + "9" * 19)[0], 400)
