"""In-memory validation of browser-generated PNG and ordinary MP4 containers."""
import struct
import zlib


def clean_png(data):
    signature = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(signature):
        raise ValueError()
    pos = 8
    compressed = bytearray()
    output = bytearray(signature)
    for index in range(4096):
        length, tag = struct.unpack_from(">I4s", data, pos)
        end = pos + 8 + length
        crc, = struct.unpack_from(">I", data, end)
        if zlib.crc32(data[pos+4:end]) != crc:
            raise ValueError()
        body = data[pos+8:end]
        if index == 0:
            w, h, depth, color, compression, filt, interlace = struct.unpack(">IIBBBBB", body)
            if (tag != b"IHDR" or not 0 < w <= 2048 or not 0 < h <= 2048
                    or depth != 8 or color not in (2, 6) or compression or filt or interlace):
                raise ValueError()
            stride = 1 + w * (3 if color == 2 else 4)
        elif tag == b"IDAT":
            compressed.extend(body)
        elif tag == b"IEND":
            if length or end + 4 != len(data):
                raise ValueError()
            decoder = zlib.decompressobj()
            pixels = decoder.decompress(compressed, stride*h+1)
            if (not decoder.eof or decoder.unused_data or len(pixels) != stride*h
                    or any(x > 4 for x in pixels[::stride])):
                raise ValueError()
            return bytes(output) + data[pos:]
        elif not tag[0] & 32:
            raise ValueError()
        if tag in (b"IHDR", b"IDAT"):
            output.extend(data[pos:end+4])
        pos = end + 4
    raise ValueError()


def clean_video(data):
    # Keep offsets into mdat stable by replacing metadata with same-size padding.
    result = bytearray(data)
    remaining = 10000
    def walk(start, stop, path):
        nonlocal remaining
        seen = set()
        while start < stop:
            remaining -= 1
            if remaining < 0:
                raise ValueError()
            size, tag = struct.unpack_from(">I4s", data, start)
            head = 8
            if size == 1:
                size, = struct.unpack_from(">Q", data, start+8)
                head = 16
            elif size == 0:
                size = stop-start
            pos, end = start+head, start+size
            if size < head or end > stop:
                raise ValueError()
            if tag in (b"udta", b"meta", b"uuid", b"free", b"skip", b"loci", b"\xa9xyz"):
                result[start+4:start+8] = b"free"
                result[pos:end] = bytes(end-pos)
            elif tag in (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"dinf"):
                if len(path) >= 8:
                    raise ValueError()
                children = walk(pos, end, path+(tag,))
                if tag == b"trak" and b"video" in children:
                    seen.add(b"video")
                if tag == b"mdia" and {b"vide", b"minf"} <= children:
                    seen.add(b"video")
            elif tag == b"hdlr" and end-pos >= 12:
                if data[pos+8:pos+12] == b"vide":
                    seen.add(b"vide")
                if end-pos > 24:
                    result[pos+24:end] = bytes(end-pos-24)
            elif tag in (b"mvhd", b"tkhd", b"mdhd"):
                n = 16 if data[pos:pos+1] == b"\x01" else 8
                if end-pos < 4+n:
                    raise ValueError()
                result[pos+4:pos+4+n] = bytes(n)
            elif tag == b"mdat" and end == pos:
                raise ValueError()
            seen.add(tag)
            start = end
        if path == (b"moov",) and not {b"mvhd", b"video"} <= seen:
            raise ValueError()
        return seen
    if not {b"ftyp", b"moov", b"mdat"} <= walk(0, len(data), ()):
        raise ValueError()
    return bytes(result)
