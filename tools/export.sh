#!/bin/sh
set -eu
board=hardware/PHC.kicad_pcb
sch=hardware/PHC.kicad_sch
kicad-cli sch erc --exit-code-violations -o checks/electrical.txt "$sch"
kicad-cli pcb drc --all-track-errors --refill-zones --save-board --schematic-parity --exit-code-violations -o checks/board.txt "$board"
kicad-cli pcb drc --all-track-errors --schematic-parity --exit-code-violations -o checks/parity.txt "$board"
kicad-cli pcb export step --drill-origin --no-dnp --subst-models --force -o hardware/PHC-board.step "$board"
kicad-cli sch export pdf -o hardware/PHC.pdf "$sch"
dst=hardware/engineering-sample
mkdir -p "$dst"
kicad-cli pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts --use-drill-file-origin -o "$dst/" "$board"
kicad-cli pcb export drill --drill-origin plot --excellon-separate-th --generate-report --report-path checks/drills.txt -o "$dst/" "$board"
kicad-cli pcb export pos --format csv --units mm --use-drill-file-origin --exclude-dnp -o hardware/placements.csv "$board"
kicad-cli pcb export svg --layers F.Fab,B.Fab --common-layers Edge.Cuts --page-size-mode 2 --exclude-drawing-sheet --mode-multi -o hardware/ "$board"
kicad-cli pcb render --width 2600 --height 1800 --quality high --zoom 1.3 --side top --background transparent -o site/board.png "$board"
kicad-cli pcb render --width 2600 --height 1800 --quality high --zoom 1.3 --side bottom --background transparent -o site/bottom.png "$board"
kicad-cli pcb export svg --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu --page-size-mode 2 --exclude-drawing-sheet --mode-multi --black-and-white -o hardware/ "$board"
