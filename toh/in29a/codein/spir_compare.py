#!/usr/bin/env python3
import argparse
import base64
import csv
import gzip
import hashlib
import io
import os
import sqlite3
import tarfile
from pathlib import Path

try:
    import zstandard
except ImportError:
    zstandard = None

BLOB_SIZE = 2**21
PAGE_SIZE = 256
SECTOR_SIZE = 4096


def sha(data):
    return hashlib.sha256(data).hexdigest()


def filename_timestamp(name):
    """Extract likely Unix timestamp from filename."""
    import re
    matches = re.findall(r'(?<!\d)(1\d{9})(?!\d)', name)
    return int(matches[0]) if matches else None


def init_db(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS snapshots (
        id INTEGER PRIMARY KEY,
        source TEXT,
        size INTEGER,
        filename_ts INTEGER,
        sha256 TEXT,
        UNIQUE(source, sha256)
    );

    CREATE TABLE IF NOT EXISTS pages (
        snapshot_id INTEGER,
        granularity INTEGER,
        page_offset INTEGER,
        sha256 TEXT,
        FOREIGN KEY(snapshot_id) REFERENCES snapshots(id)
    );

    CREATE INDEX IF NOT EXISTS page_lookup
    ON pages(granularity, page_offset, snapshot_id);

    CREATE TABLE IF NOT EXISTS comparisons (
        snapshot_id INTEGER,
        baseline_id INTEGER,
        granularity INTEGER,
        identical INTEGER,
        different INTEGER,
        FOREIGN KEY(snapshot_id) REFERENCES snapshots(id)
    );
    """)
    db.commit()


def save_blob(db, source, data):
    digest = sha(data)
    ts = filename_timestamp(source)

    cur = db.execute("""
        INSERT OR IGNORE INTO snapshots
        (source, size, filename_ts, sha256)
        VALUES (?, ?, ?, ?)
    """, (source, len(data), ts, digest))

    db.commit()

    row = db.execute(
        "SELECT id FROM snapshots WHERE source=? AND sha256=?",
        (source, digest)
    ).fetchone()

    sid = row[0]

    if cur.rowcount:
        for granularity in (PAGE_SIZE, SECTOR_SIZE):
            rows = []
            for offset in range(0, len(data), granularity):
                chunk = data[offset:offset + granularity]
                rows.append((
                    sid, granularity, offset, sha(chunk)
                ))

            db.executemany("""
                INSERT INTO pages
                (snapshot_id, granularity, page_offset, sha256)
                VALUES (?, ?, ?, ?)
            """, rows)

        db.commit()

    return sid, digest


def inspect_payload(db, name, data, stats):
    lower = name.lower()

    # Zstandard-compressed files
    if lower.endswith(".zst"):
        if zstandard is None:
            raise RuntimeError("Install zstandard: pip install zstandard")

        try:
            with zstandard.ZstdDecompressor().stream_reader(
                io.BytesIO(data)
            ) as reader:
                decoded = reader.read()
            inspect_payload(db, name[:-4], decoded, stats)
        except Exception as e:
            print("ZSTD ERROR:", name, str(e))
            stats["errors"] += 1
        return

    # Base64-encoded blobs
    if lower.endswith(".b64"):
        try:
            decoded = base64.b64decode(data, validate=True)
            inspect_payload(db, name[:-4], decoded, stats)
        except Exception as e:
            print("BASE64 ERROR:", name, str(e))
            stats["errors"] += 1
        return

    # Tar archives, including TGZ
    if lower.endswith((".tgz", ".tar.gz", ".tar")):
        try:
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
                for member in tf:
                    if not member.isfile():
                        continue

                    f = tf.extractfile(member)
                    if f is not None:
                        payload = f.read()
                        inspect_payload(
                            db,
                            name + "!/" + member.name,
                            payload,
                            stats
                        )
        except Exception as e:
            print("TAR ERROR:", name, str(e))
            stats["errors"] += 1
        return

    # Candidate raw SPIR
    if len(data) == BLOB_SIZE:
        sid, digest = save_blob(db, name, data)

        stats["blobs"] += 1

        print(
            f"SPIR {sid:04d} "
            f"SHA256={digest} "
            f"SOURCE={name}"
        )

    elif lower.endswith((".dat", ".bin")):
        stats["wrong_size"] += 1
        print(f"SIZE MISMATCH {len(data)}: {name}")


def scan_path(db, path, stats):
    if path.is_dir():
        for child in sorted(path.iterdir()):
            scan_path(db, child, stats)
        return

    if not path.is_file():
        return

    try:
        data = path.read_bytes()
        inspect_payload(db, str(path), data, stats)
    except Exception as e:
        print("READ ERROR:", path, str(e))
        stats["errors"] += 1


def compare_all(db, outdir):
    snapshots = db.execute("""
        SELECT id, source, sha256
        FROM snapshots ORDER BY id
    """).fetchall()

    if len(snapshots) < 2:
        print("Need at least two distinct SPIR acquisitions.")
        return

    baseline_id = snapshots[0][0]

    print("\nBASELINE:", snapshots[0][1])

    with open(outdir / "spir_comparison.csv", "w",
              newline="") as f:

        writer = csv.writer(f)
        writer.writerow([
            "snapshot_id", "source", "granularity",
            "identical_pages", "different_pages",
            "total_pages", "percent_identical"
        ])

        for sid, source, digest in snapshots[1:]:
            for granularity in (PAGE_SIZE, SECTOR_SIZE):

                base = dict(db.execute("""
                    SELECT page_offset, sha256
                    FROM pages
                    WHERE snapshot_id=? AND granularity=?
                """, (baseline_id, granularity)))

                current = dict(db.execute("""
                    SELECT page_offset, sha256
                    FROM pages
                    WHERE snapshot_id=? AND granularity=?
                """, (sid, granularity)))

                offsets = sorted(set(base) | set(current))

                identical = sum(
                    1 for x in offsets
                    if x in base and x in current
                    and base[x] == current[x]
                )

                different = len(offsets) - identical
                pct = 100 * identical / len(offsets) if offsets else 0

                db.execute("""
                    INSERT INTO comparisons
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    sid, baseline_id, granularity,
                    identical, different
                ))

                writer.writerow([
                    sid, source, granularity,
                    identical, different,
                    len(offsets), round(pct, 5)
                ])

                print(
                    f"SPIR {sid}: {granularity}-byte "
                    f"identical={identical} "
                    f"different={different} "
                    f"({pct:.3f}% identical)"
                )

    db.commit()

    # Detailed changed-page report
    with open(outdir / "spir_changed_pages.csv", "w",
              newline="") as f:

        writer = csv.writer(f)
        writer.writerow([
            "snapshot_id", "source",
            "granularity", "offset",
            "baseline_sha256", "current_sha256"
        ])

        for sid, source, digest in snapshots[1:]:
            for granularity in (PAGE_SIZE, SECTOR_SIZE):

                base = dict(db.execute("""
                    SELECT page_offset, sha256
                    FROM pages
                    WHERE snapshot_id=? AND granularity=?
                """, (baseline_id, granularity)))

                current = dict(db.execute("""
                    SELECT page_offset, sha256
                    FROM pages
                    WHERE snapshot_id=? AND granularity=?
                """, (sid, granularity)))

                for offset in sorted(set(base) | set(current)):
                    if base.get(offset) != current.get(offset):
                        writer.writerow([
                            sid, source, granularity,
                            f"0x{offset:06X}",
                            base.get(offset, ""),
                            current.get(offset, "")
                        ])


def main():
    parser = argparse.ArgumentParser(
        description="GMC-800 multi-SPIR forensic comparator"
    )

    parser.add_argument("inputs", nargs="+")
    parser.add_argument("-o", "--output", default="spir_analysis")
    args = parser.parse_args()

    outdir = Path(args.output)
    outdir.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(outdir / "spir_analysis.sqlite")
    init_db(db)

    stats = {
        "blobs": 0,
        "wrong_size": 0,
        "errors": 0
    }

    for item in args.inputs:
        scan_path(db, Path(item), stats)

    print("\nSCAN SUMMARY")
    print(stats)

    compare_all(db, outdir)

    db.close()

    print("\nOUTPUT:", outdir.resolve())


if __name__ == "__main__":
    main()

