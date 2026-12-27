#!/bin/bash -x


SD="/m/sda4/srv/mirror/debian/debian12dvd1_mount"

TD=/m/debian/debian12dvd1_mount

mount /m/sda4 -o ro || true

test -d "${SD}/pool" || exit 1

test -d "${TD}/pool" && exit 0

test -d "${TD}" || mkdir -p "${TD}"

umount "${TD}" || true
umount "${TD}" || true

mount --bind "${SD}" "${TD}"

