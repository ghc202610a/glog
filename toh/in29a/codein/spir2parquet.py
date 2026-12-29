#!/usr/bin/env python3

"""
GMC-800 SPIR history to Parquet converter.

Standalone derivative of the GeigerLog GMC history parser.

Original parser:
    GeigerLog 2.2pre08
    Author: ullix
    Copyright 2016-2026
    GPL-3.0-or-later

Device configuration:
    GMC-800Re2.00

Usage:
    spir2parquet.py input.spir

Output:
    ./input.spir.parquet

Dependency:
    pip install pyarrow
"""

import sys
import os
import time
import datetime
import hashlib
import re
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq


# ============================================================
# GMC-800 CONFIGURATION
# ============================================================

GMC_CLOCK_IS_DEAD = False

GMC_DEVICE_DETECTED = "GMC-800Re2.00"

KEEP_FF = True

TIMESTAMP_CORRECTION_SECONDS = -3600

USV_NUMERATOR = 14.0
USV_DENOMINATOR = 1538.0

BATCH_SIZE = 100000

COMPRESSION = "zstd"
COMPRESSION_LEVEL = 15


# ============================================================
# OUTPUT SCHEMA
# ============================================================

SCHEMA = pa.schema([
    ("letime_s", pa.int64()),
    ("uSv_per_h", pa.float32()),
    ("cpm", pa.int32()),
    ("cps", pa.int32()),
])


# ============================================================
# UTILITIES
# ============================================================

def sha512_file(filename):

    digest = hashlib.sha512()

    with open(filename, "rb") as f:

        for chunk in iter(
            lambda: f.read(1024 * 1024),
            b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def datestr2num(value):

    parsed = datetime.datetime.strptime(
        value,
        "%Y-%m-%d %H:%M:%S"
    )

    return time.mktime(parsed.timetuple())


def timestamp_to_epoch(timestamp):

    value = datetime.datetime.fromtimestamp(
        timestamp
    ).strftime("%Y-%m-%d %H:%M:%S")

    return int(datestr2num(value)) + TIMESTAMP_CORRECTION_SECONDS


def uSv_per_h_gmc800(cpm):

    return round(
        float(cpm) * USV_NUMERATOR / USV_DENOMINATOR,
        2
    )


# ============================================================
# GMC HISTORY PARSER
# ============================================================

class GMC800Parser:

    def __init__(self, hist):

        self.hist = hist

        self.histCPSCum = [0] * 60

        self.CPSmode = True

        self.rectimestamp = 0

        self.savetext = "Dummy"

        self.saveinterval = 1

        self.cpxValid = 1

        self.cpms = 1

        self.tubeSelected = 0

        self.rows = 0

        self.warnings = 0

        self.saving_modes = {
            0: ("history saving off", 0, True, 1),
            1: ("CPS, save every second", 1, True, 1),
            2: ("CPM, save every minute", 60, False, 1),
            3: ("CPM, save every hour", 3600, False, 1),
            4: ("CPS, threshold", 1, True, 1),
            5: ("CPM, threshold", 60, False, 1),
        }

        self.tag_pattern = re.compile(
            b"\x55\xaa\x00......\x55\xaa[\x00\x01\x02\x03]",
            re.DOTALL
        )

    # --------------------------------------------------------

    def prepare(self):

        match = self.tag_pattern.search(self.hist)

        if match is None:

            raise ValueError(
                "No GMC DateTime tag found in SPIR history"
            )

        first = match.start()

        # Restore circular-buffer ordering.

        self.hist = self.hist + self.hist[:first]

        # Original GeigerLog behavior.

        self.hist = self.hist.rstrip(b"\xff")

        if not self.hist:

            raise ValueError("Empty history after removing trailing FF")

        self.rec = self.hist

        self.length = len(self.rec)

    # --------------------------------------------------------

    def set_datetime(self, i):

        if i + 12 > self.length:

            raise ValueError(
                f"Truncated DateTime tag at byte {i}"
            )

        if GMC_CLOCK_IS_DEAD:

            return

        YY = self.rec[i + 3]
        MM = self.rec[i + 4]
        DD = self.rec[i + 5]

        hh = self.rec[i + 6]
        mm = self.rec[i + 7]
        ss = self.rec[i + 8]

        rectime = (
            f"20{YY:02d}-{MM:02d}-{DD:02d} "
            f"{hh:02d}:{mm:02d}:{ss:02d}"
        )

        try:

            self.rectimestamp = datestr2num(rectime)

        except ValueError as exc:

            raise ValueError(
                f"Invalid GMC timestamp at byte {i}: {rectime}"
            ) from exc

        mode = self.rec[i + 11]

        if mode not in self.saving_modes:

            self.savetext = (
                f"ERROR: INVALID HISTORY SAVE MODE {mode}"
            )

            self.saveinterval = 0
            self.cpxValid = -1
            self.CPSmode = True
            self.cpms = 0

            return

        (
            self.savetext,
            self.saveinterval,
            self.CPSmode,
            self.cpxValid
        ) = self.saving_modes[mode]

        self.cpms = 0 if mode in (0, 2, 5) else 1

    # --------------------------------------------------------

    def measurement(self, i, cpx):

        # Preserve original GeigerLog calculation.

        cpmtime = self.rectimestamp + (
            self.cpms * self.saveinterval
        )

        if self.CPSmode:

            self.histCPSCum.append(cpx)

            self.histCPSCum = self.histCPSCum[1:]

            cpm = sum(self.histCPSCum)

            cps = cpx

        else:

            self.histCPSCum = [0] * 60

            cpm = cpx

            cps = None

        # GMC-800 has one tube.
        #
        # Original GeigerLog uses pointer 2 when tubeSelected=0.
        #
        # Preserve the original primary measurement selection.

        if self.tubeSelected == 0:

            pass

        elif self.tubeSelected == 1:

            cpm = None
            cps = None

        elif self.tubeSelected == 2:

            cpm = None
            cps = None

        else:

            cpm = -abs(cpm)
            if cps is not None:
                cps = -abs(cps)

        timestamp = timestamp_to_epoch(cpmtime)

        if cpm is None:

            usv = None

        else:

            usv = uSv_per_h_gmc800(cpm)

        self.rows += 1

        return (
            timestamp,
            usv,
            cpm,
            cps
        )

    # --------------------------------------------------------

    def parse(self):

        self.prepare()

        rec = self.rec

        lh = self.length

        i = 0

        # GMC-800 firmware tag definitions.
        #
        # 00 = DateTime
        # 01 = Double-byte measurement
        # 02 = Triple-byte measurement
        # 03 = Quad-byte measurement
        # 04 = ASCII note/location
        # 05 = Tube selection

        while i < lh:

            r = rec[i]

            if r == 0x55:

                # A 0x55 at the end of the buffer is a
                # genuine count, not a tag.

                if i + 2 >= lh:

                    yield self.measurement(
                        i,
                        r * self.cpxValid
                    )

                    i += 1
                    self.cpms += 1

                    continue

                if rec[i + 1] != 0xaa:

                    yield self.measurement(
                        i,
                        r * self.cpxValid
                    )

                    i += 1
                    self.cpms += 1

                    continue

                qualifier = rec[i + 2]

                # ------------------------------------------------
                # DateTime tag
                # ------------------------------------------------

                if qualifier == 0:

                    self.set_datetime(i)

                    i += 12

                    continue

                # ------------------------------------------------
                # Double-byte count
                # ------------------------------------------------

                if qualifier == 1:

                    if i + 5 > lh:

                        raise ValueError(
                            f"Truncated double-byte record at {i}"
                        )

                    msb = rec[i + 3]

                    lsb = rec[i + 4]

                    cpx = msb * 256 + lsb

                    if self.CPSmode:

                        cpx &= 0x3fff

                    cpx *= self.cpxValid

                    yield self.measurement(i, cpx)

                    i += 5

                    self.cpms += 1

                    continue

                # ------------------------------------------------
                # Tube selection
                # ------------------------------------------------

                if qualifier == 5:

                    if i + 4 > lh:

                        raise ValueError(
                            f"Truncated tube selection at {i}"
                        )

                    self.tubeSelected = rec[i + 3]

                    i += 4

                    self.cpms = 0

                    continue

                # ------------------------------------------------
                # Invalid qualifier
                # ------------------------------------------------

                if qualifier >= 6:

                    self.cpxValid = -1

                    cpx = rec[i + 3] * self.cpxValid

                    yield self.measurement(i, cpx)

                    i += 1

                    self.cpms += 1

                    continue

                # ------------------------------------------------
                # ASCII note/location
                # ------------------------------------------------

                if qualifier == 2:

                    if i + 4 > lh:

                        raise ValueError(
                            f"Truncated ASCII record at {i}"
                        )

                    count = rec[i + 3]

                    end = i + 4 + count

                    if end > lh:

                        raise ValueError(
                            f"Truncated ASCII payload at {i}"
                        )

                    i = end

                    continue

                # ------------------------------------------------
                # Triple-byte count
                # ------------------------------------------------

                if qualifier == 3:

                    if i + 6 > lh:

                        raise ValueError(
                            f"Truncated triple-byte record at {i}"
                        )

                    msb = rec[i + 3]

                    isb = rec[i + 4]

                    lsb = rec[i + 5]

                    cpx = (
                        (msb * 256 + isb) * 256 + lsb
                    )

                    cpx *= self.cpxValid

                    yield self.measurement(i, cpx)

                    i += 6

                    self.cpms += 1

                    continue

                # ------------------------------------------------
                # Quad-byte count
                # ------------------------------------------------

                if qualifier == 4:

                    if i + 7 > lh:

                        raise ValueError(
                            f"Truncated quad-byte record at {i}"
                        )

                    msb = rec[i + 3]

                    isb = rec[i + 4]

                    isb0 = rec[i + 5]

                    lsb = rec[i + 6]

                    cpx = (
                        ((msb * 256 + isb) * 256 + isb0)
                        * 256 + lsb
                    )

                    cpx *= self.cpxValid

                    yield self.measurement(i, cpx)

                    i += 7

                    self.cpms += 1

                    continue

                raise ValueError(
                    f"Unknown GMC tag qualifier {qualifier} at {i}"
                )

            # ----------------------------------------------------
            # 0xFF
            # ----------------------------------------------------

            if r == 0xff:

                if KEEP_FF:

                    yield self.measurement(
                        i,
                        r * self.cpxValid
                    )

                    self.cpms += 1

                i += 1

                continue

            # ----------------------------------------------------
            # Single-byte count
            # ----------------------------------------------------

            yield self.measurement(
                i,
                r * self.cpxValid
            )

            i += 1

            self.cpms += 1


# ============================================================
# PARQUET BATCH WRITER
# ============================================================

class ParquetOutput:

    def __init__(self, writer):

        self.writer = writer

        self.rows = []

        self.total_rows = 0

    def add(self, row):

        self.rows.append(row)

        if len(self.rows) >= BATCH_SIZE:

            self.flush()

    def flush(self):

        if not self.rows:

            return

        columns = list(zip(*self.rows))

        arrays = [

            pa.array(
                columns[0],
                type=pa.int64()
            ),

            pa.array(
                columns[1],
                type=pa.float32()
            ),

            pa.array(
                columns[2],
                type=pa.int32()
            ),

            pa.array(
                columns[3],
                type=pa.int32()
            ),

        ]

        batch = pa.RecordBatch.from_arrays(
            arrays,
            schema=SCHEMA
        )

        self.writer.write_batch(batch)

        self.total_rows += len(self.rows)

        self.rows.clear()


# ============================================================
# MAIN
# ============================================================

def main():

    if len(sys.argv) != 2:

        print(
            f"Usage: {sys.argv[0]} <input.spir>",
            file=sys.stderr
        )

        return 1

    source = os.path.abspath(sys.argv[1])

    if not os.path.isfile(source):

        print(
            f"ERROR: Input file not found: {source}",
            file=sys.stderr
        )

        return 1

    filename = os.path.basename(source)

    output = os.path.join(
        os.getcwd(),
        filename + ".parquet"
    )

    start_time = time.time()

    print("GMC-800 SPIR to Parquet")
    print("=======================")

    print(f"Input:  {source}")

    print("Calculating source SHA-512...")

    source_hash = sha512_file(source)

    print(f"SHA-512: {source_hash}")

    print("Reading SPIR...")

    with open(source, "rb") as f:

        hist = f.read()

    input_size = len(hist)

    if b"ERROR" in hist[:6]:

        print("ERROR: Input contains GMC error response.")

        return 1

    # Remove optional GMC DataOrigin header.

    if hist[:11] == b"DataOrigin:":

        if len(hist) < 128:

            print("ERROR: Truncated DataOrigin header.")

            return 1

        hist = hist[128:]

    if not hist:

        print("ERROR: Empty SPIR history.")

        return 1

    # --------------------------------------------------------
    # Metadata
    # --------------------------------------------------------

    metadata = {

        b"format": b"radiation-measurements",

        b"format_version": b"1",

        b"source_filename": filename.encode("utf-8"),

        b"source_path": source.encode("utf-8"),

        b"source_sha512": source_hash.encode("ascii"),

        b"spir_sha512hex": source_hash.encode("ascii"),

        b"spir_file_name": source.encode("utf-8"),

        b"source_format": b"GMC SPIR",

        b"device": GMC_DEVICE_DETECTED.encode("ascii"),

        b"timestamp_unit": b"unix_seconds",

        b"timestamp_timezone": (
            time.tzname[0].encode("ascii", errors="replace")
        ),

        b"timestamp_correction_seconds": (
            str(TIMESTAMP_CORRECTION_SECONDS).encode("ascii")
        ),

        b"radiation_unit": b"uSv_per_h",

        b"calibration_numerator": b"14.0",

        b"calibration_denominator": b"1538.0",

        b"keepFF": str(KEEP_FF).encode("ascii"),

        b"GMC_ClockIsDead": (
            str(GMC_CLOCK_IS_DEAD).encode("ascii")
        ),

        b"columns": b"letime_s,uSv_per_h,cpm,cps",

        b"compression": COMPRESSION.encode("ascii"),

    }

    schema = SCHEMA.with_metadata(metadata)

    # --------------------------------------------------------
    # Temporary output
    # --------------------------------------------------------

    fd, temporary = tempfile.mkstemp(
        prefix=filename + ".",
        suffix=".tmp",
        dir=os.getcwd()
    )

    os.close(fd)

    writer = None

    try:

        writer = pq.ParquetWriter(
            temporary,
            schema,
            compression=COMPRESSION,
            compression_level=COMPRESSION_LEVEL,
            use_dictionary=True,
            write_statistics=True
        )

        parser = GMC800Parser(hist)

        destination = ParquetOutput(writer)

        print("Parsing SPIR and writing Parquet...")

        for row in parser.parse():

            destination.add(row)

            if (
                destination.total_rows
                and destination.total_rows % 500000 == 0
            ):

                print(
                    f"  Written: {destination.total_rows:,} rows"
                )

        destination.flush()

        writer.close()

        writer = None

        # ----------------------------------------------------
        # Final metadata
        # ----------------------------------------------------

        final_metadata = dict(metadata)

        final_metadata[b"rows"] = str(
            destination.total_rows
        ).encode("ascii")

        final_metadata[b"original_size_bytes"] = str(
            input_size
        ).encode("ascii")

        final_metadata[b"parser"] = (
            b"standalone-gmc800-parquet-v1"
        )

        final_schema = SCHEMA.with_metadata(
            final_metadata
        )

        # Rebuild the Parquet footer with final row count.
        # Data is copied in batches, not loaded into memory.

        fd2, revised = tempfile.mkstemp(
            prefix=filename + ".",
            suffix=".tmp",
            dir=os.getcwd()
        )

        os.close(fd2)

        try:

            parquet_file = pq.ParquetFile(temporary)

            revised_writer = pq.ParquetWriter(
                revised,
                final_schema,
                compression=COMPRESSION,
                compression_level=COMPRESSION_LEVEL,
                use_dictionary=True,
                write_statistics=True
            )

            for batch in parquet_file.iter_batches(
                batch_size=BATCH_SIZE
            ):

                revised_writer.write_batch(
                    batch
                )

            revised_writer.close()

            os.replace(revised, temporary)

        except Exception:

            if os.path.exists(revised):

                os.unlink(revised)

            raise

        # Atomic final output.

        os.replace(temporary, output)

    except Exception:

        if writer is not None:

            writer.close()

        if os.path.exists(temporary):

            os.unlink(temporary)

        raise

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    output_size = os.path.getsize(output)

    elapsed = time.time() - start_time

    print()
    print("SUCCESS")
    print("=======")

    print(f"Input:        {source}")

    print(f"Output:       {output}")

    print(f"Measurements: {parser.rows:,}")

    print(f"Input size:   {input_size:,} bytes")

    print(f"Output size:  {output_size:,} bytes")

    print(
        f"Size ratio:   {output_size / input_size * 100:.2f}%"
    )

    print(
        f"Reduction:    {(1 - output_size / input_size) * 100:.2f}%"
    )

    print(f"Elapsed:      {elapsed:.2f} seconds")

    print(f"SHA-512:      {source_hash}")

    return 0


# ============================================================

if __name__ == "__main__":

    try:

        sys.exit(main())

    except KeyboardInterrupt:

        print("\nInterrupted.")

        sys.exit(130)

    except Exception as exc:

        print(
            f"FATAL: {type(exc).__name__}: {exc}",
            file=sys.stderr
        )

        sys.exit(1)

