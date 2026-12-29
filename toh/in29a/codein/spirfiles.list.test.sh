#!/usr/bin/bash -x

P="${1}"

test -x "${1}" || { echo "ERROR: Usage: ${0} program_name_to_invoke_on_spir_file_list" ; exit 1 ; }

function process() {
        test -r "${1}" || { echo "ERROR: Cannot read file argument: ${0} ${P} ${1}" ; exit 1 ; }
        echo
        echo
        "${P}" "${1}"
        echo
        echo
}

for f in \
        "/home/dvu1/dv/gc/sb/0/dv_x/F/n1/proc0/n1_spir/gc_1796861792_2026_12_09_161632_spir_blob.dat"   \
        "/home/dvu1/dv/gc/sb/0/dv_x/F/n1/proc0/n1_spir/gc_1796862924_2026_12_09_163524_spir_blob.dat"   \
        "/home/dvu1/dv/gc/sb/0/dv_x/F/n1/proc0/n1_spir/gc_1798346492_2026_12_26_204132_spir_blob.dat"   \
        "/home/dvu1/dv/gc/sb/0/dv_x/F/n1/proc0/n1_spir/gc_1798347243_2026_12_26_205403_spir_blob.dat"   \
        "/home/dvu1/dv/gc/sb/0/dv_x/F/n1/proc0/n1_spir/gc_1798347995_2026_12_26_210635_spir_blob.dat"   \
        "/home/dvu1/dv/gc/sb/0/dv_x/F/n1/proc0/n1_spir/gc_1798348746_2026_12_26_211906_spir_blob.dat"   \
        "/home/dvu1/dv/gc/sb/0/dv_x/F/n1/proc0/n1_spir/gc_1798349497_2026_12_26_213137_spir_blob.dat"   ; \
        do process "${f}" ; done ;

/bin/true <<EOF

EOF

