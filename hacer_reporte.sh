#!/bin/bash
# Hace TODO el reporte de la FIFO y lo deja en reporte/:
#
#     ./hacer_reporte.sh
#
#   velocidad.md / .csv / .png   velocidad y errores
#   EXPLICACION.md               que hace cada script, como se calcula todo y texto para el reporte
#   recursos.md                  LUT, Block RAM, frecuencias, consumo
#   rtl_*.png / .svg             imagenes del RTL
#
# Necesita la tarjeta conectada. Si cambiaste el Verilog, primero lo compila.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
mkdir -p reporte

echo "=== 1 de 4: FPGA"
compilar=no
for f in build/ft601.bit build/ft601_routed.dcp; do [ -f "$f" ] || compilar=si; done
for f in ft601.v ft601_loopback.v pcileech_ft601.v pcileech_100t484_x1_captaindma_100t.xdc; do
    [ "ft601/$f" -nt build/ft601_routed.dcp ] && compilar=si
done
if [ $compilar = si ]; then
    echo "El Verilog cambio: compilando (unos 3 minutos)..."
    ./compilar_fpga.sh >/dev/null || { echo "ERROR: no compilo. Mira build/vivado.log"; exit 1; }
fi
./programar_fpga.sh >/dev/null || { echo "ERROR: no se pudo programar. Corre ./programar_fpga.sh para ver por que"; exit 1; }
echo "Programada."

echo; echo "=== 2 de 4: velocidad"
python3 -B medir_velocidad.py

echo; echo "=== 3 de 4: recursos y frecuencias"
./reporte_fpga.sh >/dev/null
cp REPORTE_FPGA.md reporte/recursos.md
echo "Listo."

echo; echo "=== 4 de 4: imagenes del RTL"
./imagen_rtl.sh

echo; echo "TERMINADO. Todo esta en: $PWD/reporte"
ls reporte
