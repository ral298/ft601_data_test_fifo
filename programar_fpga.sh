#!/bin/bash
# Programa la FPGA 75T por JTAG con Vivado, sin abrir la interfaz grafica.
#
#   ./programar_fpga.sh                 usa build/ft601.bit (compilar_fpga.sh)
#   ./programar_fpga.sh otro.bit        usa otro bitstream
#   VIVADO=/ruta/bin/vivado ./programar_fpga.sh     usa otra version de Vivado
#
# La programacion es volatil: al quitar la alimentacion se pierde.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# El proyecto se compilo con Vivado 2025.1 (tambien hay un 2022.2 instalado)
VIVADO="${VIVADO:-/tools/Xilinx/2025.1/Vivado/bin/vivado}"
BIT="${1:-$DIR/build/ft601.bit}"

[ -x "$VIVADO" ] || { echo "ERROR: no encuentro Vivado en $VIVADO"; exit 1; }
[ -f "$BIT" ]    || { echo "ERROR: no existe el bitstream $BIT"; exit 1; }
BIT="$(realpath "$BIT")"

# Correr en un directorio temporal para no llenar el repo de basura (.Xil, logs)
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cd "$TMP"

"$VIVADO" -mode batch -nojournal -nolog -notrace \
    -source "$DIR/programar_fpga.tcl" -tclargs "$BIT"

# La FPGA controla el reset del FT601: esperar a que vuelva a aparecer en USB
echo "Esperando al FT601 en USB..."
sleep 2
for _ in $(seq 10); do
    if lsusb -d 0403:601f >/dev/null; then echo "FT601 listo."; exit 0; fi
    sleep 1
done
echo "AVISO: FPGA programada, pero el FT601 (0403:601f) no aparece en USB."
exit 2
