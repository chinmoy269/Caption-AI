"""Offline integration checks using a synthetic photo, MP4 headers and a stub provider."""
import base64
import io
import json
import struct
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

import app
from check_gemini import sample


def box(tag, data):
    return struct.pack(">I4s", 8+len(data), tag) + data


def clip(seconds):
    header = struct.pack(">IIIII", 0, 0, 0, 1000, seconds*1000)
    return box(b"ftyp", b"isom") + box(b"moov", box(b"mvhd", header))


def response(req, timeout):
    payload = json.loads(req.data)
    schema = payload["generationConfig"]["responseSchema"]
    mime = payload["contents"][0]["parts"][0]["inline_data"]["mime_type"]
    count = 3 if mime == "video/mp4" else 5
    assert schema["minItems"] == schema["maxItems"] == count
    values = ["ঘুমিয়ে পড়ছে আকাশ", "A quiet evening", "सुनहरी शाम", "Soft light", "Last light"]
    result = {"candidates":[{"content":{"parts":[{"text":json.dumps(values[:count])}]}}]}
    return io.BytesIO(json.dumps(result).encode())


class LocalTest(unittest.TestCase):
    @patch("app.read_key", return_value="dummy")
    @patch("urllib.request.OpenerDirector.open")
    def test_translation(self, fake, key):
        port = self.server.server_port
        headers = {"Origin":f"http://127.0.0.1:{port}", "Content-Type":"application/json"}
        for target, expected in [("Hindi","शाम"),("Bengali","সন্ধ্যা"),("English","Evening"),("Invalid",None)]:
            result = {"candidates":[{"content":{"parts":[{"text":json.dumps([expected])}]}}]}
            fake.return_value = io.BytesIO(json.dumps(result).encode())
            conn = HTTPConnection(app.HOST, port, timeout=5)
            conn.request("POST","/translate",json.dumps({"caption":"Dusk","target":target}),headers)
            res = conn.getresponse()
            self.assertEqual(res.status,200 if expected else 400)
            if expected:
                self.assertEqual(json.loads(res.read()),expected)
                payload = json.loads(fake.call_args.args[0].data)
                self.assertEqual(payload["contents"],[{"parts":[{"text":"Dusk"}]}])
                self.assertIn(target,payload["systemInstruction"]["parts"][0]["text"])
            conn.close()
        self.assertEqual(fake.call_count,3)

    def setUp(self):
        self.server = app.ThreadingHTTPServer((app.HOST, 0), app.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, data, mime, origin=None):
        port = self.server.server_port
        conn = HTTPConnection(app.HOST, port, timeout=5)
        opts = dict(language="Bengali", note="শান্ত", style="Auto", length="Short")
        conn.request("POST","/generate",data,{"Origin":origin or f"http://127.0.0.1:{port}",
            "Content-Type":mime,"X-Settings":base64.b64encode(json.dumps(opts).encode()).decode()})
        res = conn.getresponse()
        return res.status, json.loads(res.read())

    @patch("app.read_key", return_value="dummy")
    @patch("urllib.request.OpenerDirector.open", side_effect=response)
    def test_flow(self, fake, key):
        photo = base64.b64decode(sample())
        for data, mime, count in [(photo,"image/png",5),(clip(60),"video/mp4",3)]:
            code, values = self.call(data,mime)
            self.assertEqual(code,200)
            self.assertEqual(len(values), count)
        self.assertEqual(self.call(clip(61),"video/mp4")[0],400)
        self.assertEqual(self.call(b"no","image/png")[0],400)
        self.assertEqual(self.call(photo,"image/png","https://example.com")[0],403)
        self.assertEqual(fake.call_count,2)
        conn = HTTPConnection(app.HOST,self.server.server_port)
        conn.request("GET","/.env")
        self.assertEqual(conn.getresponse().status,404)


if __name__ == "__main__":
    unittest.main()
