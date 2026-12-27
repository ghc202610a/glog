#!/usr/bin/bash -x

DTOP="${1:-.}"

T=$(date '+%s_%Y%m%d_%H%M%S')

F0="${T}.files0"

find "${DTOP}" -xdev -type f -print0 > "${F0}"

xargs -0 ls -l		< "${F0}" > "${F0}_lsl.txt"
xargs -0 sha512sum	< "${F0}" > "${F0}_sha512s.txt"
xargs -0 sha256sum	< "${F0}" > "${F0}_sha256s.txt"
xargs -0 sha1sum	< "${F0}" > "${F0}_sha1s.txt"
