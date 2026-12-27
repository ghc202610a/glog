#!/usr/bin/bash -x

T="$(now.sh)"
TRF="tr_${T}.txt"

DV="/dev/ttyACM0"

TDIR="$(now.sh)"
mkdir -p "${TDIR}"
cd "${TDIR}" || exit 1

now.sh > "${TRF}"

script -a --command="gcdownload.py ${DV} ${DV}"  "${TRF}"

echo "DONE"

