#!/bin/bash
# Muestra recursos, frecuencias y consumo del diseno actual de la FPGA,
# y los guarda en REPORTE_FPGA.txt y REPORTE_FPGA.md
#
#   ./reporte_fpga.sh
#
# Necesita haber compilado antes con ./compilar_fpga.sh. No toca la tarjeta.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VIVADO="${VIVADO:-/tools/Xilinx/2025.1/Vivado/bin/vivado}"
DCP="$DIR/build/ft601_routed.dcp"

[ -x "$VIVADO" ] || { echo "ERROR: no encuentro Vivado en $VIVADO"; exit 1; }
[ -f "$DCP" ]    || { echo "ERROR: falta $DCP. Corre primero ./compilar_fpga.sh"; exit 1; }
for f in ft601.v ft601_loopback.v pcileech_ft601.v pcileech_100t484_x1_captaindma_100t.xdc; do
    [ "$DIR/ft601/$f" -nt "$DCP" ] && echo "AVISO: ft601/$f cambio despues de compilar; el reporte es del diseno anterior." >&2
done

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
echo "Leyendo el diseno con Vivado (tarda unos 30 s)..." >&2
cd "$TMP"
if ! "$VIVADO" -mode batch -nojournal -notrace -log "$TMP/vivado.log" \
        -source "$DIR/reporte_fpga.tcl" -tclargs "$DCP" "$TMP" >/dev/null 2>&1; then
    grep -E '^ERROR' "$TMP/vivado.log" || tail -20 "$TMP/vivado.log"
    echo "ERROR: Vivado no pudo generar el reporte"; exit 1
fi
cp utilizacion.rpt modulos.rpt timing.rpt potencia.rpt "$DIR/build/"
python3 "$DIR/reporte_fpga.py" "$TMP" "$DIR"
