#!/bin/zsh
# Export fabrication files for one routed board:  ./export.sh 60 left
#   pcb/fab/<variant>_<hand>/  gerbers zip, drill files, JLCPCB BOM + CPL, DRC + ERC reports, schematic PDF, renders
# Also (re)generates the schematic in pcb/out/ and checks it against the board.
set -e; setopt null_glob
cd "$(dirname "$0")"
V=$1; H=$2; N=split_print_v2_${V}_${H}; D=out/${V}_${H}; F=fab/${V}_${H}
KICAD=${KICAD:-/Applications/KiCad/KiCad.app/Contents}
KC=$KICAD/MacOS/kicad-cli
KPY=$KICAD/Frameworks/Python.framework/Versions/Current/bin/python3
rm -rf $F; mkdir -p $F/gerber
# schematic: generate, ERC, and prove its netlist equals the PCB's
python3 ../tools/gen_schematic.py $V $H
$KC sch erc --format json --severity-all -o $F/erc.json $D/$N.kicad_sch > /dev/null 2>&1 || true
python3 ../tools/erc_summary.py $F/erc.json || true
$KC sch erc --severity-all -o $F/${N}_erc.rpt $D/$N.kicad_sch > /dev/null 2>&1 || true
$KC sch export netlist --format kicadsexpr -o $F/sch.net $D/$N.kicad_sch > /dev/null 2>&1
$KPY generate_pcb.py link $V $H $F/sch.net 2>&1 | grep -v -E "Debug:|wxApp" || true
$KPY ../tools/check_netlist.py $F/sch.net $D/$N.kicad_pcb 2>&1 | grep -v -E "Debug:|wxApp"
$KC sch export pdf -o $F/${N}_schematic.pdf $D/$N.kicad_sch > /dev/null 2>&1
rm -f $F/erc.json $F/sch.net
$KC pcb export gerbers -o $F/gerber/ -l F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
    --subtract-soldermask $D/$N.kicad_pcb > /dev/null
$KC pcb export drill -o $F/gerber/ --format excellon --excellon-units mm --excellon-separate-th \
    --generate-map --map-format gerberx2 $D/$N.kicad_pcb > /dev/null
(cd $F/gerber && zip -q -r ../${N}_gerbers.zip . )
$KC pcb export pos -o $F/pos.csv --format csv --units mm --side both $D/$N.kicad_pcb > /dev/null
python3 ../tools/make_bom.py $V $H $F $F/pos.csv
rm -f $F/pos.csv
$KC pcb drc --schematic-parity --severity-all -o $F/${N}_drc.rpt $D/$N.kicad_pcb > /dev/null 2>&1 || true
grep -E "^\*\* Found" $F/${N}_drc.rpt | tr '\n' ' '; echo
$KC pcb render -o $F/${N}_top.png --side top -w 1600 -h 1200 $D/$N.kicad_pcb > /dev/null 2>&1
$KC pcb render -o $F/${N}_bottom.png --side bottom -w 1600 -h 1200 $D/$N.kicad_pcb > /dev/null 2>&1
rm -f $D/stage_unrouted.kicad_p* $D/freerouting.log $D/*.dsn $D/*.ses $D/drc.json $D/*.kicad_prl $D/fp-info-cache
ls $F | tr '\n' ' '; echo
