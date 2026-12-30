#!/usr/bin/env python3
"""
SPIR Preservation and Comparison Tool
======================================

Version: 0.1
Purpose:
    Inventory original GMC-800 SPIR FLASH images.
    Calculate cryptographic hashes.
    Record per-block hashes.
    Compare acquisitions byte-for-byte.
    Identify exact differing FLASH ranges.
    Maintain a SQLite evidence database.
    Generate source-traced reports and manifests.

IMPORTANT:
    Original SPIR files are NEVER modified.

    A matching SHA-512 establishes byte identity against a
    known digest, not the correctness of the original FLASH.

Usage:
    python3 spir_preserve.py file1.dat file2.dat file3.dat

    python3 spir_preserve.py /path/to/spir_directory/*.dat

    python3 spir_preserve.py --db archive.sqlite \
        --out preservation file1.dat file2.dat

Dependencies:
    Python 3 standard library only.
"""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from datetime import datetime, timezone
from itertools import combinations


VERSION = "0.1"
EXPECTED_SIZE = 2**21
DEFAULT_BLOCK = 0x800


SCHEMA = """

CREATE TABLE IF NOT EXISTS acquisitions (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    filename TEXT NOT NULL,
    size INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    sha512 TEXT NOT NULL,
    mtime_ns INTEGER,
    inventory_time TEXT NOT NULL,
    status TEXT NOT NULL,
    UNIQUE(path, sha512)
);

CREATE TABLE IF NOT EXISTS blocks (
    acquisition_id INTEGER NOT NULL,
    offset INTEGER NOT NULL,
    length INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    sha512 TEXT NOT NULL,
    PRIMARY KEY(acquisition_id, offset),
    FOREIGN KEY(acquisition_id) REFERENCES acquisitions(id)
);

CREATE TABLE IF NOT EXISTS comparisons (
    id INTEGER PRIMARY KEY,
    acquisition_a INTEGER NOT NULL,
    acquisition_b INTEGER NOT NULL,
    compared_bytes INTEGER NOT NULL,
    differing_bytes INTEGER NOT NULL,
    differing_ranges INTEGER NOT NULL,
    comparison_time TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS difference_ranges (
    comparison_id INTEGER NOT NULL,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    length INTEGER NOT NULL,
    FOREIGN KEY(comparison_id) REFERENCES comparisons(id)
);

CREATE TABLE IF NOT EXISTS processing_runs (
    id INTEGER PRIMARY KEY,
    version TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT,
    arguments TEXT
);

"""


def now():
    return datetime.now(timezone.utc).isoformat()


def hash_file(path, block_size):
    """Hash complete file and individual acquisition blocks."""

    sha256 = hashlib.sha256()
    sha512 = hashlib.sha512()

    blocks = []
    size = 0

    with open(path, "rb") as f:
        offset = 0

        while True:
            data = f.read(block_size)

            if not data:
                break

            sha256.update(data)
            sha512.update(data)

            blocks.append({
                "offset": offset,
                "length": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "sha512": hashlib.sha512(data).hexdigest()
            })

            offset += len(data)
            size += len(data)

    return {
        "size": size,
        "sha256": sha256.hexdigest(),
        "sha512": sha512.hexdigest(),
        "blocks": blocks
    }


def inventory_file(con, filename, block_size):

    path = str(Path(filename).resolve())
    stat = os.stat(path)

    result = hash_file(path, block_size)

    status = (
        "EXPECTED_SIZE"
        if result["size"] == EXPECTED_SIZE
        else "UNEXPECTED_SIZE"
    )

    #---
    con.execute("""
        INSERT INTO acquisitions
        (path, filename, size, sha256, sha512,
         mtime_ns, inventory_time, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(path, sha512) DO UPDATE SET
            inventory_time=excluded.inventory_time
    """, (
        path,
        os.path.basename(path),
        result["size"],
        result["sha256"],
        result["sha512"],
        stat.st_mtime_ns,
        now(),
        status
    ))

    row = con.execute("""
        SELECT id FROM acquisitions
        WHERE path=? AND sha512=?
    """, (path, result["sha512"])).fetchone()

    aid = row[0]

    con.execute(
        "DELETE FROM blocks WHERE acquisition_id=?",
        (aid,)
    )

    for block in result["blocks"]:
        con.execute("""
            INSERT INTO blocks
            VALUES (?, ?, ?, ?, ?)
        """, (
            aid,
            block["offset"],
            block["length"],
            block["sha256"],
            block["sha512"]
        ))

    con.commit()

    result.update({
        "id": aid,
        "path": path,
        "filename": os.path.basename(path),
        "mtime_ns": stat.st_mtime_ns,
        "status": status
    })

    return result


def differing_ranges(path_a, path_b):
    """
    Compare files by absolute FLASH offset.

    Return:
        compared byte count
        differing byte count
        list of inclusive differing ranges

    A range is a contiguous sequence of differing bytes.
    """

    ranges = []
    differing = 0
    offset = 0
    start = None
    last = None

    with open(path_a, "rb") as fa, open(path_b, "rb") as fb:

        while True:
            a = fa.read(1024 * 1024)
            b = fb.read(1024 * 1024)

            if not a and not b:
                break

            if len(a) != len(b):
                raise ValueError("File sizes differ; comparison aborted")

            for i, (x, y) in enumerate(zip(a, b)):

                pos = offset + i

                if x != y:
                    differing += 1

                    if start is None:
                        start = pos

                    last = pos

                elif start is not None:
                    ranges.append((start, last))
                    start = None

            offset += len(a)

    if start is not None:
        ranges.append((start, last))

    return offset, differing, ranges


def add_comparison(con, a, b):

    compared, differing, ranges = differing_ranges(
        a["path"], b["path"]
    )

    cur = con.execute("""
        INSERT INTO comparisons
        (acquisition_a, acquisition_b, compared_bytes,
         differing_bytes, differing_ranges, comparison_time)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        a["id"],
        b["id"],
        compared,
        differing,
        len(ranges),
        now()
    ))

    cid = cur.lastrowid

    for start, end in ranges:
        con.execute("""
            INSERT INTO difference_ranges
            VALUES (?, ?, ?, ?)
        """, (cid, start, end, end - start + 1))

    con.commit()

    return {
        "file_a": a["filename"],
        "file_b": b["filename"],
        "compared_bytes": compared,
        "differing_bytes": differing,
        "identical_bytes": compared - differing,
        "differing_ranges": len(ranges),
        "ranges": [
            {
                "start": f"0x{s:06X}",
                "end": f"0x{e:06X}",
                "length": e - s + 1
            }
            for s, e in ranges
        ]
    }


def write_artifact(outdir, name, data):

    path = outdir / name

    with open(path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

    digest = hashlib.sha512(data).hexdigest()

    with open(str(path) + ".sha512", "w") as f:
        f.write(f"{digest}  {name}\n")
        f.flush()
        os.fsync(f.fileno())

    return digest


def main():

    parser = argparse.ArgumentParser(
        description="GMC-800 SPIR preservation and comparison"
    )

    parser.add_argument(
        "files",
        nargs="+",
        help="SPIR binary files"
    )

    parser.add_argument(
        "--db",
        default="spir_evidence.sqlite",
        help="SQLite evidence database"
    )

    parser.add_argument(
        "--out",
        default="spir_preservation",
        help="Output directory"
    )

    parser.add_argument(
        "--block-size",
        type=lambda x: int(x, 0),
        default=DEFAULT_BLOCK
    )

    parser.add_argument(
        "--max-ranges",
        type=int,
        default=100,
        help="Maximum differing ranges printed per comparison"
    )

    args = parser.parse_args()

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(args.db)
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)

    start = now()

    cur = con.execute("""
        INSERT INTO processing_runs
        (version, start_time, arguments)
        VALUES (?, ?, ?)
    """, (VERSION, start, json.dumps(vars(args))))

    run_id = cur.lastrowid
    con.commit()

    acquisitions = []

    print("\nSPIR PRESERVATION")
    print("=================")

    for filename in args.files:

        print(f"\nFILE: {filename}")

        try:
            result = inventory_file(
                con, filename, args.block_size
            )

        except Exception as exc:
            print(f"ERROR: {exc}")
            continue

        acquisitions.append(result)

        print("Size:   ", result["size"])
        print("SHA256: ", result["sha256"])
        print("SHA512: ", result["sha512"])
        print("Blocks: ", len(result["blocks"]))
        print("Status: ", result["status"])

    comparisons = []

    print("\nPAIRWISE COMPARISONS")
    print("===================")

    for a, b in combinations(acquisitions, 2):

        result = add_comparison(con, a, b)
        comparisons.append(result)

        print(f"\n{result['file_a']}")
        print(f"VS {result['file_b']}")

        print("Differing bytes:",
              result["differing_bytes"])

        print("Identical bytes:",
              result["identical_bytes"])

        print("Differing ranges:",
              result["differing_ranges"])

        for r in result["ranges"][:args.max_ranges]:
            print(
                f"  {r['start']} - {r['end']} "
                f"({r['length']} bytes)"
            )

        if result["differing_ranges"] > args.max_ranges:
            print("  ... additional ranges omitted")

    manifest = {
        "format": "SPIR-PRESERVATION-MANIFEST-1",
        "software_version": VERSION,
        "created_utc": now(),
        "expected_image_size": EXPECTED_SIZE,
        "block_size": args.block_size,
        "acquisitions": [
            {
                k: v for k, v in a.items()
                if k != "blocks"
            }
            | {"block_count": len(a["blocks"])}
            for a in acquisitions
        ],
        "comparisons": comparisons
    }

    manifest_bytes = (
        json.dumps(manifest, indent=2, sort_keys=True)
        + "\n"
    ).encode()

    manifest_hash = write_artifact(
        outdir, "manifest.json", manifest_bytes
    )

    report = []

    report.append("SPIR PRESERVATION REPORT")
    report.append("========================")
    report.append(f"Software: {VERSION}")
    report.append(f"Created: {now()}")
    report.append("")

    for a in acquisitions:
        report.extend([
            f"FILE: {a['path']}",
            f"SIZE: {a['size']}",
            f"SHA256: {a['sha256']}",
            f"SHA512: {a['sha512']}",
            f"STATUS: {a['status']}",
            f"BLOCKS: {len(a['blocks'])}",
            ""
        ])

    report.append("PAIRWISE COMPARISONS")

    for c in comparisons:
        report.extend([
            f"{c['file_a']} VS {c['file_b']}",
            f"Identical bytes: {c['identical_bytes']}",
            f"Differing bytes: {c['differing_bytes']}",
            f"Differing ranges: {c['differing_ranges']}",
            ""
        ])

        for r in c["ranges"]:
            report.append(
                f"  {r['start']}-{r['end']} "
                f"({r['length']} bytes)"
            )

    report_bytes = ("\n".join(report) + "\n").encode()

    report_hash = write_artifact(
        outdir, "preservation_report.txt", report_bytes
    )

    con.execute("""
        UPDATE processing_runs
        SET end_time=?
        WHERE id=?
    """, (now(), run_id))

    con.commit()

    # Make a self-contained database backup.
    backup_path = outdir / "spir_evidence.sqlite"

    backup = sqlite3.connect(backup_path)

    con.backup(backup)

    backup.close()

    con.close()

    print("\nARCHIVE ARTIFACTS")
    print("=================")
    print("Manifest SHA512:", manifest_hash)
    print("Report SHA512:  ", report_hash)
    print("Database:       ", backup_path)
    print("Output:         ", outdir.resolve())
    print("\nCompleted:", len(acquisitions), "files")


if __name__ == "__main__":
    main()

