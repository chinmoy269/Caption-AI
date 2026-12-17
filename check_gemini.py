"""Single Gemini vision check. No photos are read from disk."""
import base64
import json
import os
from pathlib import Path
import re
import struct
import sys
import zlib
from urllib import request, error

URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent"


def sample():
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    pixels = bytearray()
    for y in range(180):
        pixels.append(0)
        for x in range(300):
            color = (252, 145, 105) if y < 120 else (31, 78, 109)
            if (x-190)**2 + (y-92)**2 < 28**2:
                color = (255, 240, 148)
            if y >= 120 and y % 6 == 0 and abs(x-190) < (y-80)//3:
                color = (255, 177, 95)
            pixels.extend(color)
    png = (bytes.fromhex("89504e470d0a1a0a") + chunk(b"IHDR", struct.pack(">IIBBBBB", 300, 180, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))
    return base64.b64encode(png).decode()


def read_key():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key
    path = Path(__file__).with_name(".env")
    if path.is_file():
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError):
            sys.exit("Could not read .env. Save it as UTF-8 and try again.")
        for line in lines:
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY":
                key = value.strip().strip("\"'")
                if key:
                    return key
    sys.exit(f"No key found. Save GEMINI_API_KEY=your_key in {path} and run again.")


def main():
    print(f"Caption AI | Gemini check v2 | {Path(__file__).resolve()}", flush=True)
    key = read_key()
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", key):
        sys.exit("Check GEMINI_API_KEY in .env for spaces, extra punctuation or line breaks.")
    if "--local-check" in sys.argv:
        print("Key format accepted. No request sent.")
        return
    parts = [{"text": "Write three short peaceful social captions inspired by this image. One each in English, Bengali script and Hindi Devanagari. One line each, no hashtags."},
             {"inline_data": {"mime_type": "image/png", "data": sample()}}]
    req = request.Request(URL, json.dumps({"contents": [{"parts": parts}]}).encode(),
                          {"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        print("Sending sample image to Gemini. Waiting for captions...", flush=True)
        with request.build_opener(NoRedirect).open(req, timeout=20) as response:
            result = json.load(response)
        lines = [p["text"] for p in result["candidates"][0]["content"]["parts"] if "text" in p and not p.get("thought")]
        print("\n".join(lines) or "No caption returned.")
    except error.HTTPError as exc:
        sys.exit(f"HTTP {exc.code}. " + {400:"Check the key and request.", 403:"Check project permissions.", 429:"Quota reached. Try later."}.get(exc.code, "Gemini request failed."))
    except TimeoutError:
        sys.exit("Gemini timed out. Try again later.")
    except OSError:
        sys.exit("Connection failed. Check internet access.")
    except (ValueError, KeyError, IndexError):
        sys.exit("No usable captions returned.")


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


if __name__ == "__main__":
    main()
