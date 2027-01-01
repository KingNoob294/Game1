import json
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

from nick.web_service import DEFAULT_PORT, create_server, port_from_env


class WebServiceTests(unittest.TestCase):
    def test_default_port(self):
        self.assertEqual(port_from_env(""), DEFAULT_PORT)
        self.assertEqual(port_from_env(None), DEFAULT_PORT)

    def test_valid_port(self):
        self.assertEqual(port_from_env("8123"), 8123)

    def test_invalid_ports_are_rejected(self):
        for value in ("abc", "0", "65536", "-1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    port_from_env(value)

    def test_port_reads_environment(self):
        with patch.dict("os.environ", {"PORT": "9001"}):
            self.assertEqual(port_from_env(), 9001)

    def test_http_routes_and_unknown_path(self):
        server = create_server(host="127.0.0.1", port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            connection = HTTPConnection("127.0.0.1", port, timeout=2)

            connection.request("GET", "/health")
            response = connection.getresponse()
            payload = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertEqual(payload, {"status": "ok", "service": "nick-web"})
            self.assertEqual(response.getheader("Cache-Control"), "no-store")

            connection.request("GET", "/")
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            self.assertIn(b"health adapter", response.read())

            connection.request("GET", "/execute")
            response = connection.getresponse()
            self.assertEqual(response.status, 404)
            self.assertEqual(json.loads(response.read()), {"error": "not_found"})
            connection.close()
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()


if __name__ == "__main__":
    unittest.main()
