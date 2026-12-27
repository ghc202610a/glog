#!/usr/bin/env python3

"""
GMC-800 / GeigerLog history reader

Input:
    GeigerLog "Show History Data with Parse Comments" output

Output:
    Timestamped one-second CPS samples
    Pandas DataFrame
    CSV file

Usage:
    python gmc_history.py history.log

"""

import sys
import re
import csv
import io
from pathlib import Path

import pandas as pd


def read_gmc_history(filename):

    rows = []
    history_mode = None

    with open(filename, "r", encoding="utf-8-sig") as f:

        for line in f:

            line = line.strip()

            if not line or line.startswith("#"):
                continue

            # GeigerLog history output is comma-separated.
            try:
                fields = next(csv.reader([line], skipinitialspace=True))
            except Exception:
                continue

            if len(fields) < 3:
                continue

            # First field is history byte index.
            try:
                index = int(fields[0].strip())
            except ValueError:
                continue

            timestamp = fields[1].strip()

            # Identify history mode from timestamp/header records.
            if "Date&Time Stamp" in ",".join(fields):
                match = re.search(
                    r"Type:'([^']+)'",
                    ",".join(fields)
                )

                if match:
                    history_mode = match.group(1)

                continue

            # Only process one-second CPS recordings.
            if history_mode and "CPS, save every second" not in history_mode:
                continue

            try:
                dt = pd.to_datetime(
                    timestamp,
                    format="%Y-%m-%d %H:%M:%S"
                )
            except (ValueError, TypeError):
                continue

            # GeigerLog columns:
            # Index, DateTime, CPM, CPS, CPM1st, CPS1st,
            # CPM2nd, CPS2nd, ParseInfo

            def number(position):
                try:
                    value = fields[position].strip()
                    return float(value) if value else None
                except (IndexError, ValueError):
                    return None

            cpm = number(2)
            cps = number(3)

            parse_info = fields[-1].strip() if len(fields) > 4 else ""

            rows.append({
                "timestamp": dt,
                "index": index,
                "CPM": cpm,
                "CPS": cps,
                "parse_info": parse_info
            })

    if not rows:
        raise ValueError(
            "No compatible one-second history records found. "
            "Check the GeigerLog parse-comment export."
        )

    df = pd.DataFrame(rows)

    df = df.sort_values("timestamp").reset_index(drop=True)

    # Elapsed seconds relative to first sample.
    df["seconds"] = (
        df["timestamp"] - df["timestamp"].iloc[0]
    ).dt.total_seconds()

    # Timestamp becomes the primary index.
    df = df.set_index("timestamp")

    return df


if __name__ == "__main__":

    if len(sys.argv) < 2:
        print("Usage: python gmc_history.py history.log")
        sys.exit(1)

    source = Path(sys.argv[1])

    df = read_gmc_history(source)

    output = source.with_name(source.stem + "_1sec.csv")

    df.to_csv(output)

    print("\nGMC-800 history loaded")
    print("----------------------")
    print("Samples:", len(df))
    print("Start:", df.index.min())
    print("End:", df.index.max())
    print("Duration:", df["seconds"].max(), "seconds")
    print("\nFirst samples:")
    print(df.head(10))
    print("\nSaved:", output)


