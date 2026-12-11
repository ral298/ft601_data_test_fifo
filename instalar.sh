#!/bin/bash
# Deja listo el controlador en C del FT601 (lib/libft601.so). Para una PC nueva o
# recien formateada (Ubuntu o Debian):
#
#     ./instalar.sh
#
# Se puede correr las veces que sea: lo que ya esta, se lo salta. Pide tu clave solo
# si hace falta instalar algo. NO instala Vivado.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[ "$(id -u)" = 0 ] && SUDO="" || SUDO="sudo"
alto() { echo; echo "ERROR: $*"; exit 1; }

echo "1) Programas necesarios"
faltan=()
command -v gcc     >/dev/null || faltan+=(gcc libc6-dev)
command -v lsusb   >/dev/null || faltan+=(usbutils)
command -v python3 >/dev/null || faltan+=(python3)
[ -f /usr/include/libusb-1.0/libusb.h ]         || faltan+=(libusb-1.0-0-dev)
python3 -c "import numpy" >/dev/null 2>&1       || faltan+=(python3-numpy)
if [ ${#faltan[@]} -gt 0 ]; then
    command -v apt-get >/dev/null || alto "instala a mano: ${faltan[*]}  (este script es para Ubuntu o Debian)"
    echo "   Instalando: ${faltan[*]}"
    # Primero sin actualizar la lista. Si hace falta, se actualiza, y no importa que
    # algun repositorio ajeno (Wine, Steam...) este caido.
    $SUDO apt-get install -y "${faltan[@]}" || {
        $SUDO apt-get update || true
        $SUDO apt-get install -y "${faltan[@]}" || alto "no se pudo instalar: ${faltan[*]}"
    }
fi
python3 -c "import numpy" >/dev/null 2>&1 || alto "tu python3 ($(command -v python3)) no tiene numpy. Corre: python3 -m pip install numpy"
echo "   listo"

echo "2) Permiso para usar el FT601 sin sudo"
if grep -qsiE '^[^#]*601f' /etc/udev/rules.d/*.rules; then
    echo "   ya estaba"
else
    echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="0403", ATTR{idProduct}=="601f", MODE="0666"' \
        | $SUDO tee /etc/udev/rules.d/99-ft601.rules >/dev/null
    $SUDO udevadm control --reload-rules
    $SUDO udevadm trigger
    echo "   listo"
fi

echo "3) Compilar libft601.so"
gcc -O2 -Wall -Wextra -fPIC -shared -o lib/libft601.so.nuevo lib/ft601.c -lusb-1.0 -lpthread
mv lib/libft601.so.nuevo lib/libft601.so
python3 -B -c "import ctypes; ctypes.CDLL('lib/libft601.so').ft_abrir" || alto "se compilo, pero no se puede cargar"
echo "   listo"

echo "4) ¿Esta conectado el FT601?"
if lsusb -d 0403:601f >/dev/null; then
    echo "   si"
else
    echo "   no. Conecta la tarjeta y programala con ./programar_fpga.sh"
fi

echo
echo "TODO LISTO. Para probar:  python3 test_ft601_stress_c.py"
