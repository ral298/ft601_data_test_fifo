#!/usr/bin/env python3
"""
Prueba de estres FT601 <-> FPGA, version con el controlador en C (lib/ft601.c).

Manda numeros al azar, la FPGA los regresa y se comparan uno por uno. A diferencia de
test_ft601_stress.py (que usa PyD3XX), aqui se manda y se lee AL MISMO TIEMPO.

    python3 test_ft601_stress_c.py
    python3 test_ft601_stress_c.py --batches 1000
    python3 test_ft601_stress_c.py --batches 1000 --words 32768
    python3 test_ft601_stress_c.py --range 0 100
"""
import argparse
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
from ft601_c import Ft601

AYUDA = "Si la FPGA no contesta, carga la prueba con ./programar_fpga.sh"


def ida_y_vuelta(f, sale):
    """Manda "sale" y regresa lo que conteste la FPGA. Todo a la vez."""
    entra = np.zeros_like(sale)
    fallo = []

    def leer():
        try:
            f.leer(entra)
        except RuntimeError as e:
            fallo.append(e)

    # El hilo es necesario: si se manda todo antes de leer, la FIFO de la FPGA
    # (32768 palabras) se llena y ya no avanza.
    h = threading.Thread(target=leer)
    h.start()
    try:
        f.escribir(sale)
    except RuntimeError as e:
        fallo.append(e)
    h.join()
    if fallo:
        raise fallo[0]
    return entra


def limpiar(f):
    """Tira lo que haya dejado a medias otro programa."""
    while len(f.leer_lo_que_haya(1 << 18, 100)):
        pass


def conectar():
    f = Ft601()
    limpiar(f)
    prueba = np.arange(1024, dtype="<u4")
    for intento in (1, 2):
        try:
            if np.array_equal(ida_y_vuelta(f, prueba), prueba):
                return f
            problema = "la FPGA regreso otra cosa"
        except RuntimeError as e:
            problema = str(e)
        if intento == 1:
            print("No contesto bien, reiniciando el FT601...", flush=True)
            f.reiniciar()
            limpiar(f)
    f.cerrar()
    raise RuntimeError(f"{problema}. {AYUDA}")


def main():
    ap = argparse.ArgumentParser(description="Prueba del FT601 con el controlador en C.")
    ap.add_argument("--batches", type=int, default=200, help="cuantas transacciones (200)")
    ap.add_argument("--words", type=int, default=1 << 20, help="palabras de 32 bits por transaccion (1048576)")
    ap.add_argument("--range", dest="rango", nargs=2, type=lambda x: int(x, 0), metavar=("MIN", "MAX"),
                    default=(0, 0xFFFFFFFF), help="valores al azar entre MIN y MAX")
    ap.add_argument("--seed", type=int, help="para repetir la misma prueba")
    ap.add_argument("--progress-every", type=int, default=50, help="mostrar avance cada N")
    a = ap.parse_args()
    lo, hi = a.rango
    if a.batches < 1 or not 1 <= a.words <= 1 << 26 or not 0 <= lo <= hi <= 0xFFFFFFFF or a.progress_every < 1:
        ap.error("numeros fuera de rango")

    rng = np.random.default_rng(a.seed)

    def generar():
        return rng.integers(lo, hi, a.words, dtype=np.uint32, endpoint=True).astype("<u4", copy=False)

    try:
        f = conectar()
    except RuntimeError as e:
        print(f"ERROR: {e}")
        return 1

    print(f"{a.batches:,} transacciones de {a.words:,} palabras ({a.words * 4 / 1e6:.2f} MB cada una)\n")
    buenas = malas = hechas = 0
    usb = 0.0
    motivo = None
    t0 = time.perf_counter()
    try:
        # mientras una viaja por USB, se va generando la que sigue
        with ThreadPoolExecutor(1) as otro:
            siguiente = otro.submit(generar)
            for k in range(1, a.batches + 1):
                sale = siguiente.result()
                if k < a.batches:
                    siguiente = otro.submit(generar)
                t = time.perf_counter()
                entra = ida_y_vuelta(f, sale)
                usb += time.perf_counter() - t
                mal = np.flatnonzero(entra != sale)
                hechas += 1
                malas += len(mal)
                buenas += a.words - len(mal)
                if len(mal):
                    i = mal[0]
                    motivo = (f"transaccion {k}: {len(mal):,} palabras distintas. La primera es la {i}: "
                              f"mande 0x{sale[i]:08X}, llego 0x{entra[i]:08X}")
                    break
                if k % a.progress_every == 0 or k == a.batches:
                    print(f"  {k:,}/{a.batches:,}   buenas: {buenas:,}   malas: {malas:,}", flush=True)
    except KeyboardInterrupt:
        motivo = "la detuviste con Ctrl+C"
    except RuntimeError as e:
        motivo = f"{e}. {AYUDA}"
    finally:
        f.cerrar()

    t = time.perf_counter() - t0
    mb = hechas * a.words * 4 / 1e6
    print(f"\nPalabras buenas: {buenas:,}\nPalabras malas:  {malas:,}")
    if hechas:
        print(f"Velocidad USB+FPGA:          {mb / usb:.0f} MB/s por sentido ({2 * mb / usb:.0f} en total)")
        print(f"Contando generar y comparar: {mb / t:.0f} MB/s por sentido")
    print(f"\nSE DETUVO: {motivo}" if motivo else "\n¡Sin errores!")
    return 1 if motivo or malas else 0


if __name__ == "__main__":
    sys.exit(main())
