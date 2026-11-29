"""Generate assets/robot.ico (the pixel robot) using only the standard library."""
import os
import struct
import zlib

SPRITE = [
    "...XXXXXXXX...",
    "...XXXXXXXX...",
    "...XEXXXXEX...",
    ".XXXXXXXXXXXX.",
    ".XXXXXXXXXXXX.",
    "...XXXXXXXX...",
    "...XXXXXXXX...",
    "...X.X..X.X...",
]
COLORS = {"X": b"\xd9\x77\x57\xff", "E": b"\x14\x14\x14\xff"}


def png(n):
    px = n // 16
    ox, oy = (n - 14 * px) // 2, (n - 8 * px) // 2
    rows = []
    for y in range(n):
        row = bytearray([0])
        for x in range(n):
            cx, cy = (x - ox) // px, (y - oy) // px
            inside = x >= ox and y >= oy and cy < 8 and cx < 14
            row += COLORS.get(SPRITE[cy][cx] if inside else ".", b"\0\0\0\0")
        rows.append(bytes(row))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows)))
            + chunk(b"IEND", b""))


def main():
    sizes = [16, 32, 48, 64, 128, 256]
    images = [png(n) for n in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset, entries = 6 + 16 * len(sizes), b""
    for n, data in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    out = os.path.join(os.path.dirname(__file__), "..", "assets", "robot.ico")
    with open(out, "wb") as f:
        f.write(header + entries + b"".join(images))
    print("wrote", os.path.normpath(out))


if __name__ == "__main__":
    main()
