#!/bin/bash -x

TOP="/usr/local/bin"

D="${TOP}/bak/$(now.sh)"

cd  "${TOP}" || exit 1

mkdir -p "${D}"
test -d "${D}" || exit 1

cd  "${D}" || exit 1

cp -p "${TOP}"/* "${D}/."

sync




