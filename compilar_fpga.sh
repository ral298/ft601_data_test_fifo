#!/bin/bash
# Compila la FPGA con Vivado sin interfaz grafica. Resultado: build/ft601.bit
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VIVADO="${VIVADO:-/tools/Xilinx/2025.1/Vivado/bin/vivado}"
mkdir -p "$DIR/build"; TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT; cd "$TMP"
"$VIVADO" -mode batch -nojournal -notrace -log "$DIR/build/vivado.log" \
    -source "$DIR/compilar_fpga.tcl" -tclargs "$DIR"
