#!/usr/bin/env python3
import sys
import os
import hashlib
import struct
import datetime as dt
from collections import Counter

def timestamp_records(b):
    out = []
    n = len(b)

    for i in range(n - 11):
        if b[i:i+3] != b'\x55\xaa\x00':
            continue
        if b[i+9:i+11] != b'\x55\xaa':
            continue

        yy, mo, day, hh, mm, ss = b[i+3:i+9]
        save = b[i+11]

        try:
            t = dt.datetime(2000 + yy, mo, day, hh, mm, ss)
        except ValueError:
            continue

        out.append((i, t, save))

    return out


def runs(b, value):
    result = []
    start = None

    for i, x in enumerate(b):
        if x == value:
            if start is None:
                start = i
        elif start is not None:
            if i - start >= 4:
                result.append((start, i-start))
            start = None

    if start is not None and len(b)-start >= 4:
        result.append((start, len(b)-start))

    return result


def main(path):
    with open(path, "rb") as f:
        b = f.read()

    n = len(b)
    sha = hashlib.sha256(b).hexdigest()

    print("SPIR-REPORT-V1")
    print("FILE", os.path.basename(path))
    print("SIZE", n)
    print("EXPECTED_SIZE", 2097152)
    print("SIZE_MATCH", n == 2097152)
    print("SHA256", sha)

    print("\n[BYTE STATISTICS]")
    print("UNIQUE", len(set(b)))
    print("FF_TOTAL", b.count(0xff))
    print("AA_TOTAL", b.count(0xaa))
    print("55_TOTAL", b.count(0x55))
    print("FF_TRAILING", len(b) - len(b.rstrip(b'\xff')))
    print("FF_INTERNAL", len(b.rstrip(b'\xff')) - b.rstrip(b'\xff').count(b'\x00') if False else b.rstrip(b'\xff').count(b'\xff'))

    print("\n[BYTE FREQUENCIES]")
    for x, count in Counter(b).most_common(16):
        print(f"{x:02X} {count} {count/n:.5%}")

    print("\n[MARKER INVENTORY]")
    print("55AA_TOTAL", b.count(b'\x55\xaa'))

    for q in range(256):
        count = sum(
            1 for i in range(n-2)
            if b[i:i+2] == b'\x55\xaa' and b[i+2] == q
        )
        if count:
            print(f"55AA_{q:02X} {count}")

    print("\n[LONG FF RUNS]")
    ff = runs(b, 0xff)
    print("COUNT", len(ff))
    for off, length in sorted(ff, key=lambda x: -x[1])[:30]:
        print(f"{off:08X} LEN={length}")

    print("\n[TIMESTAMP RECORDS]")
    ts = timestamp_records(b)
    print("COUNT", len(ts))

    if not ts:
        return

    print("FIRST", ts[0][0], ts[0][1], "SAVE", ts[0][2])
    print("LAST ", ts[-1][0], ts[-1][1], "SAVE", ts[-1][2])

    deltas = []
    for a, c in zip(ts, ts[1:]):
        seconds = int((c[1]-a[1]).total_seconds())
        deltas.append(seconds)

    print("DELTA_COUNT", len(deltas))
    print("DELTA_FREQUENCIES", Counter(deltas).most_common(20))

    print("\n[CHRONOLOGY ANOMALIES]")
    anomalies = 0

    for j, (a, c) in enumerate(zip(ts, ts[1:])):
        delta = int((c[1]-a[1]).total_seconds())

        if delta < 0 or delta == 0 or abs(delta) > 600 or delta not in (179,180,181,182):
            anomalies += 1
            print(
                f"{a[0]:08X} {a[1]} -> "
                f"{c[0]:08X} {c[1]} "
                f"DELTA={delta:+d}s "
                f"OFFDELTA={c[0]-a[0]}"
            )

    print("ANOMALY_COUNT", anomalies)

    print("\n[OFFSET DISTRIBUTION]")
    for pct in range(0, 100, 10):
        off = n * pct // 100
        print(f"{pct:02d}% {off:08X}")

    print("\n[END REPORT]")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 spir_report.py file.dat")
        sys.exit(1)

    main(sys.argv[1])

