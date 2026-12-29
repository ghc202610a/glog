#!/usr/bin/env python3

import sys
import os
import csv
import hashlib

import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.csv as pacsv


def sha512_file(filename):
    digest = hashlib.sha512()

    with open(filename, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def main():

    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.csv>")
        sys.exit(1)

    source = os.path.abspath(sys.argv[1])

    if not os.path.isfile(source):
        sys.exit(f"Error: File not found: {source}")

    filename = os.path.basename(source)
    output = os.path.join(os.getcwd(), filename + ".parquet")

    print(f"Input:  {source}")
    print("Calculating CSV SHA-512...")

    csv_hash = sha512_file(source)

    print(f"CSV SHA-512: {csv_hash}")

    print("Reading CSV metadata...")

    with open(source, "r", newline="") as f:
        reader = csv.reader(f)

        header = next(reader)
        attribution = next(reader)

    columns = dict(zip(header, attribution))

    spir_hash = columns.get("spir_sha512hex", "")
    spir_filename = columns.get("spir_file_name", "")

    print(f"SPIR SHA-512: {spir_hash}")
    print(f"SPIR file:    {spir_filename}")

    print("Reading measurements...")

    # Read CSV, skipping the attribution row.
    # Read CSV, preserving header and skipping attribution row.
    table = pacsv.read_csv(
        source,
        read_options=pacsv.ReadOptions(
            skip_rows_after_names=1
        )
    )

    # Retain only measurement columns.
    table = table.select([
        "letime_s",
        "uSv_per_h",
        "cpm",
        "cps"
    ])

    # Optimize storage types.
    table = table.cast(pa.schema([
        ("letime_s", pa.int64()),
        ("uSv_per_h", pa.float32()),
        ("cpm", pa.uint16()),
        ("cps", pa.uint16())
    ]))

    # Embed metadata.
    metadata = {
        b"format": b"radiation-measurements",
        b"version": b"1",
        b"source_filename": filename.encode(),
        b"source_sha512": csv_hash.encode(),
        b"spir_sha512hex": spir_hash.encode(),
        b"spir_file_name": spir_filename.encode(),
        b"source_format": b"csv",
        b"timestamp_unit": b"unix_seconds",
        b"radiation_unit": b"uSv_per_h",
        b"rows": str(table.num_rows).encode(),
    }

    table = table.replace_schema_metadata(metadata)

    print("Writing Parquet (ZSTD)...")

    pq.write_table(
        table,
        output,
        compression="zstd",
        compression_level=15,
        use_dictionary=True,
        write_statistics=True
    )

    input_size = os.path.getsize(source)
    output_size = os.path.getsize(output)

    print()
    print("Conversion complete.")
    print(f"Rows:       {table.num_rows:,}")
    print(f"Input:      {input_size:,} bytes")
    print(f"Output:     {output}")
    print(f"Parquet:    {output_size:,} bytes")
    print(f"Ratio:      {output_size / input_size * 100:.2f}%")
    print(f"Saved:      {(1 - output_size / input_size) * 100:.2f}%")


if __name__ == "__main__":
    main()
