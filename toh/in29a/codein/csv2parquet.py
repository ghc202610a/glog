#!/usr/bin/env python3

import sys
import os
import hashlib
import pyarrow as pa
import pyarrow.csv as csv
import pyarrow.parquet as pq


def sha512_file(filename):
    """Calculate SHA-512 of original file."""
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
        print(f"Error: File not found: {source}")
        sys.exit(1)

    filename = os.path.basename(source)
    output = os.path.join(
        os.getcwd(),
        filename + ".parquet"
    )

    print(f"Input:  {source}")
    print("Calculating SHA-512...")

    source_hash = sha512_file(source)

    print(f"SHA-512: {source_hash}")

    print("Reading CSV...")

    # Skip the first two lines; third line contains column headers.
    table = csv.read_csv(
        source,
        read_options=csv.ReadOptions(skip_rows=2)
    )

    # Retain only desired columns.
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

    # Embed source attribution and dataset metadata.
    metadata = {
        b"format": b"radiation-measurements",
        b"version": b"1",
        b"source_filename": filename.encode("utf-8"),
        b"source_sha512": source_hash.encode("ascii"),
        b"source_format": b"csv",
        b"timestamp_unit": b"unix_seconds",
        b"radiation_unit": b"uSv_per_h",
        b"columns": b"letime_s,uSv_per_h,cpm,cps",
        b"rows": str(table.num_rows).encode("ascii"),
    }

    table = table.replace_schema_metadata(metadata)

    print("Writing Parquet (ZSTD compression)...")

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
    print(f"Input size: {input_size:,} bytes")
    print(f"Output:     {output}")
    print(f"Parquet:    {output_size:,} bytes")
    print(f"Ratio:      {output_size / input_size * 100:.2f}%")
    print(f"Saved:      {(1 - output_size / input_size) * 100:.2f}%")


if __name__ == "__main__":
    main()
