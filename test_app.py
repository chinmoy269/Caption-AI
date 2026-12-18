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
    media = box(b"hdlr",bytes(8)+b"vide") + box(b"minf",box(b"stbl",b""))
    track = box(b"trak",box(b"mdia",media))
    return box(b"ftyp", b"isom") + box(b"moov", box(b"mvhd", header)+track+box(b"udta",b"SECRET")) + box(b"mdat", b"sample")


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
            headers["X-Consent"] = self.grant("translate")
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

    def post(self, path, data, token=""):
        port = self.server.server_port
        conn = HTTPConnection(app.HOST, port, timeout=5)
        headers = {"Origin":f"http://127.0.0.1:{port}", "Content-Type":"application/json", "X-Consent":token}
        conn.request("POST",path,json.dumps(data),headers)
        res = conn.getresponse()
        return res.status, json.loads(res.read())

    def grant(self, action):
        code, token = self.post("/permission",dict(action=action,terms=True,privacy=True,allow=True))
        self.assertEqual(code,200)
        return token

    @patch("app.ask",return_value=["ok"])
    def test_consent(self, ask):
        data = dict(caption="hello", target="Hindi")
        for key in ("allow","privacy","terms"):
            params = dict(action="translate",terms=True,privacy=True,allow=True)
            params[key] = False
            self.assertEqual(self.post("/permission",params)[0],403)
        self.assertEqual(self.post("/translate",data)[0],403)
        self.assertEqual(self.post("/translate",data,self.grant("generate"))[0],403)
        token = self.grant("translate")
        self.assertEqual(self.post("/translate",data,token)[0],200)
        self.assertEqual(self.post("/translate",data,token)[0],403)
        expired = self.grant("translate")
        self.server.consent.tokens[expired] = ("translate",0)
        self.assertEqual(self.post("/translate",data,expired)[0],403)
        self.assertEqual(ask.call_count,1)

    def test_limit(self):
        for i in range(15):
            self.grant("generate")
        self.assertEqual(self.post("/permission",dict(action="generate",terms=True,privacy=True,allow=True))[0],429)

    def test_metadata(self):
        import zlib
        photo = base64.b64decode(sample())
        tag = b"tEXtGPS"+bytes(1)+b"SECRET"
        tagged = photo[:33]+struct.pack(">I",len(tag)-4)+tag+struct.pack(">I",zlib.crc32(tag))+photo[33:]
        self.assertEqual(app.validate(tagged,"image/png"),photo)
        clean = app.validate(clip(3),"video/mp4")
        self.assertNotIn(b"SECRET",clean)
        self.assertEqual(len(clean),len(clip(3)))
        for data in (photo[:-1],photo+b"hidden",photo[:20]+bytes(300)):
            self.assertRaises(ValueError,app.validate,data,"image/png")
        self.assertRaises(ValueError,app.validate,clip(1)[:-6],"video/mp4")

    def test_pages(self):
        for url in ("/","/privacy","/terms"):
            conn = HTTPConnection(app.HOST,self.server.server_port)
            conn.request("GET",url)
            res = conn.getresponse()
            self.assertEqual(res.status,200)
            self.assertEqual(res.getheader("Cache-Control"),"no-store")
            self.assertIn(b"Caption AI",res.read())
            conn.close()

    def call(self, data, mime, origin=None):
        port = self.server.server_port
        conn = HTTPConnection(app.HOST, port, timeout=5)
        opts = dict(language="Bengali", note="শান্ত", style="Auto", length="Short, up to 12 words")
        conn.request("POST","/generate",data,{"Origin":origin or f"http://127.0.0.1:{port}",
            "Content-Type":mime,"X-Consent":self.grant("generate"),"X-Settings":base64.b64encode(json.dumps(opts).encode()).decode()})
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
