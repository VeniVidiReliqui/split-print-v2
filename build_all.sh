#!/bin/zsh
# Regenerate everything from the parameters in layout/layout.py and pcb/circuit.py.
#   PY = a python3 with:  shapely numpy matplotlib build123d      (pip install ...)
#   KiCad 10 for the PCB steps, Java 17+ and tools/freerouting-1.9.0.jar for autorouting.
set -e
cd "$(dirname "$0")"
export PY=${PY:-python3}
$PY layout/gen_layout.py                     # key positions, outline, holes  -> layout/generated/
for v in 60 48; do for h in left right; do
  pcb/build.sh $v $h                         # place, route, DRC              -> pcb/out/
  pcb/export.sh $v $h                        # schematic + ERC + parity, gerbers, BOM, CPL -> pcb/fab/
done; done
$PY case/case.py                             # trays + MX/Choc plates         -> case/out/
$PY tools/gen_qmk.py                         # QMK keyboard definition        -> firmware/
$PY tools/make_netlist_doc.py                # docs/NETLIST.md
