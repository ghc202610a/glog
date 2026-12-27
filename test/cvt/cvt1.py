#!/usr/bin/env python3
"""
GMC-800 raw SPIR binary -> timestamped Pandas samples.

Usage:
    python gmc800_spir.py gmc800.spir.bin

Optional CFG:
    python gmc800_spir.py gmc800.spir.bin gmc800.cfg.bin

Output:
    gmc800_samples.csv
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd


def read_spir(filename):
    """Read untouched SPIR flash bytes."""
    data = Path(filename).read_bytes()

    if not data:
        raise ValueError("Empty SPIR file")

    print(f"SPIR size: {len(data):,} bytes")
    print(f"First bytes: {data[:32].hex(' ')}")

    return data


def inspect_cfg(filename):
    """Inspect, but do not modify, the CFG image."""
    data = Path(filename).read_bytes()

    print(f"CFG size: {len(data):,} bytes")

    if len(data) != 512:
        print("WARNING: CFG is not 512 bytes")

    return data


def decode_spir(data):
    """
    GMC-800 history decoder.

    IMPORTANT:
    Implement the actual GMC-800 2.0x record layout here.
    Do not assume fixed-width records: history contains
    timestamp/type information and variable record forms.

    The older GeigerLog parser is the reference for the
    historical record reconstruction algorithm.
    """

    raise NotImplementedError(
        "Exact GMC-800 2.0x binary record layout must be verified."
    )


def main():

    if len(sys.argv) < 2:
        print(
            "Usage: python gmc800_spir.py "
            "history.bin [configuration.bin]"
        )
        return

    spir_file = sys.argv[1]

    data = read_spir(spir_file)

    if len(sys.argv) >= 3:
        inspect_cfg(sys.argv[2])

    samples = decode_spir(data)

    df = pd.DataFrame(samples)

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")
    df["elapsed_seconds"] = (
        df["timestamp"] - df["timestamp"].iloc[0]
    ).dt.total_seconds()

    df = df.set_index("timestamp")

    output = Path(spir_file).with_name(
        Path(spir_file).stem + "_samples.csv"
    )

    df.to_csv(output)

    print(df.head())
    print(f"\nSamples: {len(df)}")
    print(f"Output: {output}")


if __name__ == "__main__":
    main()

