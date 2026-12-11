#!/bin/bash
# Saca las imagenes del RTL con Vivado y las guarda en reporte/ (PNG y SVG).
#
#     ./imagen_rtl.sh
#
# Tarda medio minuto y no toca la tarjeta. Sirve aunque estes por SSH: Vivado dibuja en
# una pantalla virtual (Xvfb). Si falta, la instala y te pide tu clave una sola vez.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VIVADO="${VIVADO:-/tools/Xilinx/2025.1/Vivado/bin/vivado}"
XVFB="${XVFB:-Xvfb}"
SAL="$DIR/reporte"
[ -x "$VIVADO" ] || { echo "ERROR: no encuentro Vivado en $VIVADO"; exit 1; }
faltan=()
command -v "$XVFB"   >/dev/null                   || faltan+=(xvfb)
command -v pdftoppm  >/dev/null                   || faltan+=(poppler-utils)
python3 -c "import PIL" >/dev/null 2>&1           || faltan+=(python3-pil)
if [ ${#faltan[@]} -gt 0 ]; then
    echo "Instalando: ${faltan[*]}"
    # Primero sin actualizar la lista. Si hace falta, se actualiza, y no importa que
    # algun repositorio ajeno (Wine, Steam...) este caido.
    sudo apt-get install -y "${faltan[@]}" || {
        sudo apt-get update || true
        sudo apt-get install -y "${faltan[@]}" || { echo "ERROR: no se pudo instalar. Corre: sudo apt install ${faltan[*]}"; exit 1; }
    }
fi

TMP="$(mktemp -d)"; XPID=""
trap '[ -n "$XPID" ] && kill "$XPID" 2>/dev/null; rm -rf "$TMP"' EXIT
mkdir -p "$SAL" "$TMP/v"; cd "$TMP"

# Copia de los .v sin las marcas de depuracion, que ensucian el dibujo
for f in ft601_loopback.v pcileech_ft601.v ft601.v; do
    sed 's/(\* *mark_debug *= *"true" *\*)//g' "$DIR/ft601/$f" > "v/$f"
done

cat > rtl.tcl <<'TCL'
set_part xc7a75tfgg484-2
read_verilog [glob v/*.v]
synth_design -rtl -top ft601 -part xc7a75tfgg484-2 -name rtl
start_gui
proc dibuja {nombre que} {
    show_schematic -name $nombre $que
    write_schematic -name $nombre -force -format pdf -orientation landscape $nombre.pdf
    write_schematic -name $nombre -force -format svg $nombre.svg
}
# 1. Solo los modulos y como se conectan (sin LEDs ni reset)
dibuja rtl_1_modulos [concat [get_cells {i_pcileech_ft601 loop i_bloques core_din_n_reg[*] core_din_wr_en_n_reg}] \
                             [get_ports {ft601_clk ft601_data[*] ft601_be[*] ft601_rxf_n ft601_txe_n ft601_wr_n ft601_rd_n ft601_oe_n}]]
# 2. Todo el top
dibuja rtl_2_top_completo [concat [get_cells] [get_ports]]
# 3 a 5. Cada modulo por dentro
foreach {inst nombre} {loop rtl_3_fifo i_bloques rtl_4_bloques i_pcileech_ft601 rtl_5_controlador_ft601} {
    current_instance $inst
    dibuja $nombre [get_cells]
    current_instance
}
stop_gui
exit
TCL

echo "Dibujando con Vivado (medio minuto)..."
exec 3> pantalla
"$XVFB" -displayfd 3 -screen 0 1920x1200x24 >xvfb.log 2>&1 &
XPID=$!
for _ in $(seq 50); do [ -s pantalla ] && break; sleep 0.1; done
[ -s pantalla ] || { cat xvfb.log; echo "ERROR: no arranco la pantalla virtual"; exit 1; }
if ! DISPLAY=":$(cat pantalla)" timeout 600 "$VIVADO" -mode batch -nojournal -log vivado.log -source rtl.tcl >/dev/null 2>&1; then
    grep -E '^ERROR' vivado.log || tail -20 vivado.log
    echo "ERROR: Vivado no pudo dibujar"; exit 1
fi

python3 - "$SAL" <<'PY'
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageChops
Image.MAX_IMAGE_PIXELS = None
sal = Path(sys.argv[1])
pdfs = sorted(Path(".").glob("rtl_*.pdf"))
if len(pdfs) != 5:
    sys.exit(f"ERROR: Vivado solo hizo {len(pdfs)} de 5 imagenes")
for p in pdfs:
    ppp = 900 if "controlador" in p.stem else 500           # el mas grande, con mas detalle
    subprocess.run(["pdftoppm", "-r", str(ppp), "-png", "-singlefile", p, p.stem], check=True)
    im = Image.open(p.stem + ".png").convert("RGB")
    caja = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    im = im.crop(caja)                                      # quitar lo blanco
    if im.height > im.width:                                # Vivado lo saca acostado
        im = im.rotate(-90, expand=True)
    m = 40
    lienzo = Image.new("RGB", (im.width + 2 * m, im.height + 2 * m), "white")
    lienzo.paste(im, (m, m))
    lienzo.save(sal / (p.stem + ".png"), dpi=(300, 300), optimize=True)
    (sal / (p.stem + ".svg")).write_bytes(Path(p.stem + ".svg").read_bytes())
    print(f"  reporte/{p.stem}.png   {lienzo.width} x {lienzo.height}")
PY
echo "Listo. Estan en: $SAL"
