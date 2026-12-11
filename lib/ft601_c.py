"""
Usa el FT601 desde Python, con el controlador en C (libft601.so).
"""
import ctypes
import time
from pathlib import Path

import numpy as np

ESPERA_MS = 2000                # tiempo maximo SIN AVANCE
RUTA = Path(__file__).resolve().parent / "libft601.so"


class Ft601:
    def __init__(self):
        if not RUTA.exists():
            raise RuntimeError("Falta libft601.so. Corre: ./instalar.sh")
        try:
            self.c = ctypes.CDLL(str(RUTA))
        except OSError as e:
            raise RuntimeError(f"No se pudo cargar libft601.so ({e}). Corre: ./instalar.sh")
        self.c.ft_mandar.restype = self.c.ft_leer.restype = ctypes.c_int64
        self.c.ft_mandar.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        self.c.ft_salio.argtypes = [ctypes.c_int64, ctypes.c_int]
        self.c.ft_leer.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int]
        self.abierto = False
        self.abrir()

    def abrir(self):
        e = self.c.ft_abrir()
        if e == 1:
            raise RuntimeError("No se detecto el FT601. Revisa el cable y que la FPGA este programada")
        if e:
            raise RuntimeError("No se pudo abrir el FT601: otro programa lo usa, o falta ./instalar.sh")
        self.abierto = True

    # ---- PC -> FPGA
    def mandar(self, a):
        """Forma el arreglo y regresa de inmediato. NO tocar el arreglo hasta salio()."""
        k = self.c.ft_mandar(a.ctypes.data, a.nbytes)
        if k < 0:
            raise RuntimeError("Fallo la escritura: no se pudo formar")
        return k

    def salio(self, k):
        """Espera a que ya se haya mandado lo que regreso mandar()."""
        e = self.c.ft_salio(k, ESPERA_MS)
        if e:
            raise RuntimeError("Fallo la escritura: " + ("la FPGA no recibe" if e == -1 else f"error {e}"))

    def escribir(self, a):
        """Manda el arreglo de numpy. Regresa cuando ya salio todo."""
        self.salio(self.mandar(a))

    # ---- FPGA -> PC
    def leer(self, a):
        """Llena el arreglo de numpy."""
        n = self.c.ft_leer(a.ctypes.data, a.nbytes, ESPERA_MS, 0)
        if n != a.nbytes:
            raise RuntimeError("Fallo la lectura: " + (f"error {-n}" if n < 0 else f"llegaron {n} de {a.nbytes} bytes"))

    def leer_lo_que_haya(self, n, timeout=500):
        """Lo primero que llegue, de hasta n bytes (uint8)."""
        a = np.empty(n, np.uint8)
        return a[:max(0, self.c.ft_leer(a.ctypes.data, n, timeout, 1))]

    def reiniciar(self):
        """Destraba el FT601: reinicia su puerto USB y lo vuelve a abrir."""
        self.c.ft_reiniciar()
        self.cerrar()
        time.sleep(3)
        self.abrir()

    def cerrar(self):
        if self.abierto:
            self.c.ft_cerrar()
            self.abierto = False
