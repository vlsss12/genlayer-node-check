import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from node_check import compare, sample, request


class Scenario(unittest.TestCase):
    def test_matrix(self):
        for status, code, local, ref, health in [
            ("LOCAL_STALL",2,[80]*3,[100,103,106],200),
            ("NO_REFERENCE_PROGRESS",3,[80]*3,[100]*3,200),
            ("WITHIN_LIMIT",0,[95,96,97],[100,101,102],200),
            ("LAGGING",1,[90,91,92],[100,102,104],200),
            ("CATCHING_UP",1,[80,88,94],[100,101,102],200),
            ("RECOVERING",1,[80,90,101],[100,101,102],200),
            ("HEALTH_HTTP_FAILURE",2,[99,100,101],[100,101,102],503),
            ("REFERENCE_BEHIND",3,[110,111,112],[100,101,102],200),
            ("HEAD_REGRESSION",3,[99,98,102],[100,101,102],200),
        ]:
            with self.subTest(status=status):
                result = compare([[4221,4221,a,b,health] for a,b in zip(local,ref)])
                self.assertEqual((result["status"],result["exit"]), (status,code))

    def test_chain_change(self):
        rows = [[4221,4221,1,2,200],[61999,4221,2,3,200],[4221,4221,3,4,200]]
        self.assertEqual(compare(rows)["status"], "CHECK_NETWORK")

    def test_bad_data(self):
        for bad in [[],[[4221,4221,False,1,200]]*3,[[1,2]]*3]:
            self.assertEqual(compare(bad)["exit"],3)

    def test_loopback(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(200 if self.path == "/health" else 404)
                self.end_headers()

            def do_POST(self):
                msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                value = {"eth_chainId":4221,"eth_blockNumber":100 if self.path == "/ref" else 98}[msg["method"]]
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(dict(jsonrpc="2.0", id=1, result=hex(value))).encode())

        with HTTPServer(("127.0.0.1",0),Handler) as server:
            url = "http://127.0.0.1:" + str(server.server_port)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                self.assertEqual(sample(url+"/node",url+"/ref",url+"/health"),[4221,4221,98,100,200])
            finally:
                server.shutdown()
                thread.join()

    def test_url_policy(self):
        for url in ["http://example.org", "https://example.org/?q=1", "file:///sample"]:
            with self.assertRaises(ValueError):
                request(url)
