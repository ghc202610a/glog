#!/usr/bin/env python3
# -*- coding: ascii -*-

"""
GMC-800 SPIR history to Parquet converter.

Based on GeigerLog 2.2pre08 GMC history parser.
Original parser author: ullix.
Original GeigerLog license: GPL-3.0-or-later.

Standalone GMC-800 converter.
No GeigerLog dependencies.
No CSV intermediate files.

Usage:
    spir2parquet.py input.spir

Output:
    ./input.spir.parquet
    ./input.spir.parquet.diagnostics.txt

Dependency:
    pip install pyarrow
"""

import sys
import os
import re
import time
import datetime
import hashlib
import tempfile
import argparse

import pyarrow as pa
import pyarrow.parquet as pq


# ============================================================
# GMC-800 CONFIGURATION
# ============================================================

DEVICE = "GMC-800Re2.00"

GMC_CLOCK_IS_DEAD = False

KEEP_FF = True

TIMESTAMP_CORRECTION_SECONDS = -3600

USV_NUMERATOR = 14.0
USV_DENOMINATOR = 1538.0

BATCH_SIZE = 100000

COMPRESSION = "zstd"
COMPRESSION_LEVEL = 15

# GMC-800Re2.00 firmware tag mapping.
#
# 00 = DateTime
# 01 = Double-byte count
# 02 = ASCII note/location
# 03 = Triple-byte count
# 04 = Quad-byte count
# 05 = Tube selection

HIST_TAG_ASCII = 2
HIST_TAG_TRIPLE = 3
HIST_TAG_QUAD = 4


# ============================================================
# PARQUET SCHEMA
# ============================================================
SCHEMA = pa.schema([
    ("letime_s", pa.int64()),
    ("uSv_per_h", pa.float32()),
    ("cpm", pa.int64()),
    ("cps", pa.int64()),
])

# ============================================================
# EXCEPTIONS
# ============================================================

class ParseError(Exception):
    pass


# ============================================================
# HASHING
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


# ============================================================
# ORIGINAL GEIGERLOG TIME CONVERSION
# ============================================================

def datestr2num(value):

    parsed = time.strptime(
        value,
        "%Y-%m-%d %H:%M:%S"
    )

    return time.mktime(parsed)


def original_timestamp(rectimestamp, cpms, saveinterval):

    # Preserve original GeigerLog behavior:
    #
    # 1. Convert epoch to local datetime string.
    # 2. Convert local datetime string back to local epoch.
    # 3. Apply the original -3600 second correction.

    timestamp = rectimestamp + cpms * saveinterval

    datestring = datetime.datetime.fromtimestamp(
        timestamp
    ).strftime("%Y-%m-%d %H:%M:%S")

    return (
        int(datestr2num(datestring))
        + TIMESTAMP_CORRECTION_SECONDS
    )


# ============================================================
# GMC-800 CALIBRATION
# ============================================================

def uSv_per_h_gmc800(cpm):

    value = (
        float(cpm)
        * USV_NUMERATOR
        / USV_DENOMINATOR
    )

    # Match original CSV's two-decimal formatting.

    return float(f"{value:3.2f}")


# ============================================================
# PARSER
# ============================================================

class GMC800Parser:

    def __init__(self, hist):

        self.original_length = len(hist)

        self.hist = hist

        self.first_datetime_offset = None

        self.rotation_start = 0

        self.trailing_ff = 0

        self.rectimestamp = 0

        self.savetext = "Dummy"

        self.saveinterval = 1

        self.cpxValid = 1

        self.CPSmode = True

        self.cpms = 1

        self.tubeSelected = 0

        self.histCPSCum = [0] * 60

        self.rows = 0

        self.warnings = 0

        self.errors = []

        self.mode_counts = {}

        self.first_timestamp = None

        self.last_timestamp = None

        self.timestamp_discontinuities = 0

        self.duplicate_timestamps = 0

        self.backward_timestamps = 0

        self.measurement_types = {}

        self.ascii_records = 0

        self.tube_selection_records = 0

        self.invalid_qualifiers = 0

        self.ff_measurements = 0

        self.tag_counts = {}

        self.rec = b""

        self.length = 0

        self.i = 0
        self.segments = []
        self.current_segment = None
        self.timestamp_gaps = []


        # Same regular expression as original GeigerLog.

        self.DateTimeTag = re.compile(
            b"\x55\xaa\x00......\x55\xaa[\x00\x01\x02\x03]",
            re.DOTALL
        )

    # --------------------------------------------------------
    # Diagnostics
    # --------------------------------------------------------

    def original_offset(self, position):

        if not self.original_length:
            return position

        return (
            position - self.rotation_start
        ) % self.original_length

    def warning(self, position, message):

        self.warnings += 1

        if len(self.errors) < 2000:

            self.errors.append(
                f"offset=0x{self.original_offset(position):08x} "
                f"rotated={position} {message}"
            )

    # --------------------------------------------------------
    # Circular buffer reconstruction
    # --------------------------------------------------------

    def prepare(self):

        match = self.DateTimeTag.search(self.hist)

        if match is None:

            raise ParseError(
                "No valid GMC DateTime tag found."
            )

        first = match.start()

        self.first_datetime_offset = first

        self.rotation_start = first

        # IMPORTANT:
        # This reproduces the original GeigerLog algorithm.
        #
        # Append the beginning of the buffer to its end.
        # Parsing MUST START at 'first', not at zero.

        self.hist = self.hist + self.hist[:first]

        before_clip = len(self.hist)

        self.hist = self.hist.rstrip(b"\xff")

        self.trailing_ff = before_clip - len(self.hist)

        self.rec = self.hist

        self.length = len(self.rec)

        self.i = first

        if self.i >= self.length:

            raise ParseError(
                "Circular buffer reconstruction produced no data."
            )

    # --------------------------------------------------------
    # DateTime records
    # --------------------------------------------------------

    def set_datetime(self, i):

        if i + 12 > self.length:

            raise ParseError(
                f"Truncated DateTime record at {i}"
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

        except (ValueError, OverflowError) as exc:

            raise ParseError(
                f"Invalid DateTime record at {i}: {rectime}"
            ) from exc

        mode = self.rec[i + 11]

        self.mode_counts[mode] = (
            self.mode_counts.get(mode, 0) + 1
        )

        if mode == 0:

            self.savetext = "history saving off"
            self.saveinterval = 0
            self.cpxValid = 1
            self.CPSmode = True
            self.cpms = 0

        elif mode == 1:

            self.savetext = "CPS, save every second"
            self.saveinterval = 1
            self.cpxValid = 1
            self.CPSmode = True
            self.cpms = 1

        elif mode == 2:

            self.savetext = "CPM, save every minute"
            self.saveinterval = 60
            self.cpxValid = 1
            self.CPSmode = False
            self.cpms = 0

        elif mode == 3:

            self.savetext = "CPM, save every hour"
            self.saveinterval = 3600
            self.cpxValid = 1
            self.CPSmode = False
            self.cpms = 1

        elif mode == 4:

            self.savetext = "CPS, threshold"
            self.saveinterval = 1
            self.cpxValid = 1
            self.CPSmode = True
            self.cpms = 1

        elif mode == 5:

            self.savetext = "CPM, threshold"
            self.saveinterval = 60
            self.cpxValid = 1
            self.CPSmode = False
            self.cpms = 0

        else:

            self.savetext = f"INVALID SAVE MODE {mode}"
            self.saveinterval = 0
            self.cpxValid = -1
            self.CPSmode = True
            self.cpms = 0

            self.warning(
                i,
                f"Unknown history saving mode {mode}"
            )

    # --------------------------------------------------------
    # Measurement conversion
    # --------------------------------------------------------

    def measurement(self, position, cpx):

        # Match original GeigerLog parseValueAdder().
        #
        # The original resets its local cpxValid to 1 here.

        cpxValid = 1

        if self.CPSmode:

            self.histCPSCum.append(cpx)

            self.histCPSCum = self.histCPSCum[1:]

            cpm = sum(self.histCPSCum)

            cps = cpx

        else:

            self.histCPSCum = [0] * 60

            cpm = cpx

            cps = None

        # Original GeigerLog data pointers:
        #
        # tubeSelected 0 -> d[2], d[3]
        # tubeSelected 1 -> d[4], d[5]
        # tubeSelected 2 -> d[6], d[7]
        #
        # CSV exporter selected only d[2], d[3].
        #
        # Preserve this behavior. Alternate tube selections
        # therefore produce null values in our output columns.

        if self.tubeSelected == 0:

            pass

        elif self.tubeSelected == 1:

            cpm = None
            cps = None

        elif self.tubeSelected == 2:

            cpm = None
            cps = None

        else:

            cpxValid = -1

        if cpm is not None:
            cpm *= cpxValid

        if cps is not None:
            cps *= cpxValid

        timestamp = original_timestamp(
            self.rectimestamp,
            self.cpms,
            self.saveinterval
        )

        if cpm is None:

            usv = None

        else:

            usv = uSv_per_h_gmc800(cpm)

        self.rows += 1

        self.measurement_types[
            "CPS" if self.CPSmode else "CPM"
        ] = self.measurement_types.get(
            "CPS" if self.CPSmode else "CPM", 0
        ) + 1

        self.check_timestamp(timestamp, position)

        return (
            timestamp,
            usv,
            cpm,
            cps
        )

    # --------------------------------------------------------
    # Timestamp diagnostics
    # --------------------------------------------------------

    def check_timestamp(self, timestamp, position):

        delta = None

        if self.first_timestamp is None:
            self.first_timestamp = timestamp
        #
        if self.last_timestamp is not None:
            delta = timestamp - self.last_timestamp
        #
        new_segment = (
            self.current_segment is None
            or delta is None
            or delta != 1
        )

        if new_segment:

            if self.current_segment is not None:
                self.segments.append(self.current_segment)

            self.current_segment = {
                "first": timestamp,
                "last": timestamp,
                "rows": 1,
                "offset": self.original_offset(position),
                "reason": (
                    "initial"
                    if delta is None
                    else f"timestamp delta {delta}"
                )
            }

        else:

            self.current_segment["last"] = timestamp
            self.current_segment["rows"] += 1

        if delta == 0:

            self.duplicate_timestamps += 1

            self.warning(position, "Duplicate timestamp")

        elif delta is not None and delta < 0:

            self.backward_timestamps += 1

            self.warning(
                position,
                f"Backward timestamp delta={delta}"
            )

        elif delta is not None and delta > 1:

            self.timestamp_discontinuities += 1

            gap = {
                "previous": self.last_timestamp,
                "next": timestamp,
                "seconds": delta - 1,
                "offset": self.original_offset(position)
            }

            self.timestamp_gaps.append(gap)

            self.warning(
                position,
                f"Timestamp gap: {delta - 1} missing seconds"
            )

        self.last_timestamp = timestamp

    # --------------------------------------------------------
    # Parser
    # --------------------------------------------------------

    def parse(self):

        self.prepare()

        rec = self.rec

        lh = self.length

        i = self.i

        while i < lh:

            r = rec[i]

            # ------------------------------------------------
            # 0x55
            # ------------------------------------------------

            if r == 0x55:

                # A standalone 0x55 is a genuine measurement.

                if i + 1 >= lh or rec[i + 1] != 0xaa:

                    yield self.measurement(
                        i,
                        r * self.cpxValid
                    )

                    i += 1

                    self.cpms += 1

                    continue

                if i + 2 >= lh:

                    raise ParseError(
                        f"Truncated 55 AA tag at {i}"
                    )

                qualifier = rec[i + 2]

                self.tag_counts[qualifier] = (
                    self.tag_counts.get(qualifier, 0) + 1
                )

                # --------------------------------------------
                # DateTime
                # --------------------------------------------

                if qualifier == 0:

                    self.set_datetime(i)

                    i += 12

                    continue

                # --------------------------------------------
                # Double-byte measurement
                # --------------------------------------------

                if qualifier == 1:

                    if i + 5 > lh:

                        raise ParseError(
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

                # --------------------------------------------
                # Tube selection
                # --------------------------------------------

                if qualifier == 5:

                    if i + 4 > lh:

                        raise ParseError(
                            f"Truncated tube selection at {i}"
                        )

                    self.tubeSelected = rec[i + 3]

                    self.tube_selection_records += 1

                    if self.tubeSelected not in (0, 1, 2):

                        self.warning(
                            i,
                            f"Unexpected tube selection {self.tubeSelected}"
                        )

                    i += 4

                    self.cpms = 0

                    continue

                # --------------------------------------------
                # Invalid qualifier
                # --------------------------------------------

                if qualifier >= 6:

                    if i + 4 > lh:

                        raise ParseError(
                            f"Truncated invalid qualifier record at {i}"
                        )

                    self.invalid_qualifiers += 1

                    self.cpxValid = -1

                    cpx = rec[i + 3] * self.cpxValid

                    self.warning(
                        i,
                        f"Invalid 55 AA qualifier 0x{qualifier:02x}"
                    )

                    yield self.measurement(i, cpx)

                    # Preserve original GeigerLog advancement.

                    i += 1

                    self.cpms += 1

                    continue

                # --------------------------------------------
                # ASCII note/location
                # --------------------------------------------

                if qualifier == HIST_TAG_ASCII:

                    if i + 4 > lh:

                        raise ParseError(
                            f"Truncated ASCII record at {i}"
                        )

                    count = rec[i + 3]

                    end = i + 4 + count

                    if end > lh:

                        raise ParseError(
                            f"Truncated ASCII payload at {i}: "
                            f"expected {count} bytes"
                        )

                    self.ascii_records += 1

                    i = end

                    continue

                # --------------------------------------------
                # Triple-byte measurement
                # --------------------------------------------

                if qualifier == HIST_TAG_TRIPLE:

                    if i + 6 > lh:

                        raise ParseError(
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

                # --------------------------------------------
                # Quad-byte measurement
                # --------------------------------------------

                if qualifier == HIST_TAG_QUAD:

                    if i + 7 > lh:

                        raise ParseError(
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

                raise ParseError(
                    f"Unhandled tag qualifier {qualifier} at {i}"
                )

            # ------------------------------------------------
            # 0xFF
            # ------------------------------------------------

            if r == 0xff:

                if KEEP_FF:

                    self.ff_measurements += 1

                    yield self.measurement(
                        i,
                        r * self.cpxValid
                    )

                    self.cpms += 1

                i += 1

                continue

            # ------------------------------------------------
            # Single-byte measurement
            # ------------------------------------------------

            yield self.measurement(
                i,
                r * self.cpxValid
            )

            i += 1

            self.cpms += 1

        self.i = i

        if self.current_segment is not None:
            self.segments.append(self.current_segment)
            self.current_segment = None


# ============================================================
# PARQUET OUTPUT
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
                type=pa.int64()
            ),

            pa.array(
                columns[3],
                type=pa.int64()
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
# DIAGNOSTICS OUTPUT
# ============================================================

def write_diagnostics(filename, parser, input_size, source_hash):

    lines = []

    lines.append("GMC-800 SPIR PARSER DIAGNOSTICS")
    lines.append("=" * 60)

    lines.append(f"Device: {DEVICE}")

    lines.append(f"Input bytes: {input_size}")

    lines.append(f"SHA-512: {source_hash}")

    lines.append("")

    lines.append("CIRCULAR BUFFER")
    lines.append("-" * 60)

    lines.append(
        f"Original buffer size: {parser.original_length}"
    )

    lines.append(
        f"First DateTime offset: {parser.first_datetime_offset}"
    )

    lines.append(
        f"Rotation start: {parser.rotation_start}"
    )

    lines.append(
        f"Reconstructed buffer size: {parser.length}"
    )

    lines.append(
        f"Trailing FF bytes removed: {parser.trailing_ff}"
    )

    lines.append("")

    lines.append("MEASUREMENTS")
    lines.append("-" * 60)

    lines.append(f"Total rows: {parser.rows}")

    lines.append(
        f"CPS records: {parser.measurement_types.get('CPS', 0)}"
    )

    lines.append(
        f"CPM records: {parser.measurement_types.get('CPM', 0)}"
    )

    lines.append(
        f"FF measurements: {parser.ff_measurements}"
    )

    lines.append("")

    lines.append("HISTORY MODES")
    lines.append("-" * 60)

    mode_names = {
        0: "History saving off",
        1: "CPS every second",
        2: "CPM every minute",
        3: "CPM every hour",
        4: "CPS threshold",
        5: "CPM threshold",
    }

    for mode in sorted(parser.mode_counts):

        lines.append(
            f"{mode}: {mode_names.get(mode, 'Unknown')} "
            f"({parser.mode_counts[mode]} occurrences)"
        )

    lines.append("")

    lines.append("TAG COUNTS")
    lines.append("-" * 60)

    tag_names = {
        0: "DateTime",
        1: "Double-byte measurement",
        2: "ASCII note/location",
        3: "Triple-byte measurement",
        4: "Quad-byte measurement",
        5: "Tube selection",
    }

    for tag in sorted(parser.tag_counts):

        lines.append(
            f"0x{tag:02X}: "
            f"{tag_names.get(tag, 'Invalid qualifier')} "
            f"({parser.tag_counts[tag]})"
        )

    lines.append("")

    lines.append("STRUCTURAL INFORMATION")
    lines.append("-" * 60)

    lines.append(
        f"ASCII records: {parser.ascii_records}"
    )

    lines.append(
        f"Tube selection records: {parser.tube_selection_records}"
    )

    lines.append(
        f"Invalid qualifiers: {parser.invalid_qualifiers}"
    )

    lines.append("")

    lines.append("TIMESTAMP ANALYSIS")
    lines.append("-" * 60)

    lines.append(
        f"First timestamp: {parser.first_timestamp}"
    )

    lines.append(
        f"Last timestamp: {parser.last_timestamp}"
    )

    lines.append(
        f"Duplicate timestamps: {parser.duplicate_timestamps}"
    )

    lines.append(
        f"Backward timestamps: {parser.backward_timestamps}"
    )

    lines.append(
        f"Unexpected one-second gaps: "
        f"{parser.timestamp_discontinuities}"
    )

    lines.append("")

    lines.append("WARNINGS")
    lines.append("-" * 60)

    lines.append(f"Total warnings: {parser.warnings}")

    for warning in parser.errors:

        lines.append(warning)

    if parser.warnings > len(parser.errors):

        lines.append(
            f"... {parser.warnings - len(parser.errors)} "
            f"additional warnings omitted"
        )

    #---
    lines.append("")
    lines.append("CHRONOLOGICAL SEGMENTS")
    lines.append("=" * 60)

    for number, segment in enumerate(parser.segments, 1):

        lines.append(f"Segment {number}")

        lines.append(
            f"  First: {segment['first']}"
        )

        lines.append(
            f"  Last:  {segment['last']}"
        )

        lines.append(
            f"  Rows:  {segment['rows']}"
        )

        lines.append(
            f"  Binary offset: 0x{segment['offset']:08x}"
        )

        lines.append(
            f"  Start reason: {segment['reason']}"
        )

        lines.append("")

    lines.append("TIMESTAMP GAPS")
    lines.append("=" * 60)

    for number, gap in enumerate(parser.timestamp_gaps, 1):

        lines.append(f"Gap {number}")

        lines.append(
            f"  Previous: {gap['previous']}"
        )

        lines.append(
            f"  Next: {gap['next']}"
        )

        lines.append(
            f"  Missing seconds: {gap['seconds']}"
        )

        lines.append(
            f"  Binary offset: 0x{gap['offset']:08x}"
        )

        lines.append("")

    #---
    lines.append("")

    with open(filename, "w", encoding="ascii") as f:

        f.write("\n".join(lines))

        f.write("\n")


# ============================================================
# MAIN
# ============================================================

def main():

    argp = argparse.ArgumentParser(
        description="Convert GMC-800 SPIR history directly to Parquet."
    )

    argp.add_argument("input", help="Input SPIR binary file")

    argp.add_argument(
        "--force",
        action="store_true",
        help="Replace existing output files"
    )

    args = argp.parse_args()

    source = os.path.abspath(args.input)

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

    diagnostics = output + ".diagnostics.txt"

    if not args.force:

        if os.path.exists(output):

            print(
                f"ERROR: Output already exists: {output}"
            )

            print("Use --force to replace it.")

            return 1

        if os.path.exists(diagnostics):

            print(
                f"ERROR: Diagnostics file already exists: {diagnostics}"
            )

            print("Use --force to replace it.")

            return 1

    started = time.time()

    print("GMC-800 SPIR to Parquet")
    print("=======================")

    print(f"Input: {source}")

    print("Calculating source SHA-512...")

    source_hash = sha512_file(source)

    print(f"SHA-512: {source_hash}")

    print("Reading SPIR...")

    with open(source, "rb") as f:

        hist = f.read()

    input_size = len(hist)

    if hist[:6] == b"ERROR":

        print("ERROR: Input contains GMC error response.")

        return 1

    # Preserve original GeigerLog DataOrigin handling.

    if hist[:11] == b"DataOrigin:":

        if len(hist) < 128:

            print("ERROR: Truncated DataOrigin header.")

            return 1

        hist = hist[128:]

    if not hist:

        print("ERROR: Empty SPIR history.")

        return 1

    parser = GMC800Parser(hist)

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

        b"device": DEVICE.encode("ascii"),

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

        b"history_parser": b"GeigerLog_2.2pre08_derivative",

        b"columns": b"letime_s,uSv_per_h,cpm,cps",

        b"compression": COMPRESSION.encode("ascii"),

    }

    schema = SCHEMA.with_metadata(metadata)

    # --------------------------------------------------------
    # Temporary files
    # --------------------------------------------------------

    fd, temporary = tempfile.mkstemp(
        prefix=filename + ".",
        suffix=".tmp",
        dir=os.getcwd()
    )

    os.close(fd)

    fd, temporary_diag = tempfile.mkstemp(
        prefix=filename + ".",
        suffix=".diag.tmp",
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

        destination = ParquetOutput(writer)

        print("Parsing SPIR and writing Parquet...")
        
        next_progress = 500000

        for row in parser.parse():

            destination.add(row)
            
            if destination.total_rows >= next_progress:
                print(
                    f"  Written: {destination.total_rows:,} rows"
                )
                next_progress += 500000

        destination.flush()

        writer.close()

        writer = None

        # The Parquet footer already contains the actual row count.
        # No second read/write/compression pass is necessary.

        if destination.total_rows != parser.rows:

            raise RuntimeError(
                "Internal row count mismatch."
            )

        # ----------------------------------------------------
        # Diagnostics
        # ----------------------------------------------------

        write_diagnostics(
            temporary_diag,
            parser,
            input_size,
            source_hash
        )

        # ----------------------------------------------------
        # Finalize outputs
        # ----------------------------------------------------

        if args.force:

            os.replace(temporary, output)

            os.replace(temporary_diag, diagnostics)

        else:

            # Refuse to overwrite files created by another process.

            if os.path.exists(output):

                raise FileExistsError(output)

            if os.path.exists(diagnostics):

                raise FileExistsError(diagnostics)

            os.link(temporary, output)

            os.unlink(temporary)

            os.link(temporary_diag, diagnostics)

            os.unlink(temporary_diag)

    except Exception:

        if writer is not None:

            writer.close()

        for path in (temporary, temporary_diag):

            if os.path.exists(path):

                os.unlink(path)

        raise

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    output_size = os.path.getsize(output)

    elapsed = time.time() - started

    print()
    print("SUCCESS")
    print("=======")

    print(f"Input:        {source}")

    print(f"Parquet:      {output}")

    print(f"Diagnostics:  {diagnostics}")

    print(f"Measurements: {parser.rows:,}")

    print(f"Input size:   {input_size:,} bytes")

    print(f"Output size:  {output_size:,} bytes")

    print(
        f"Size ratio:   {output_size / input_size * 100:.2f}%"
    )

    print(
        f"Reduction:    {(1 - output_size / input_size) * 100:.2f}%"
    )

    print(f"Warnings:     {parser.warnings:,}")

    print(
        f"Timestamp gaps: {parser.timestamp_discontinuities:,}"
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

