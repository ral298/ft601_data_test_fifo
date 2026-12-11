#!/usr/bin/env python3
"""Genera estimulos con numpy, simula con Icarus y compara con numpy.

  python3 sim/correr_sim.py                        # Verilog actual (ft601/)
  python3 sim/correr_sim.py --src otra_carpeta       # Verilog de otra carpeta
"""
import argparse, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
K = 1024
U = lambda a, b: (lambda r, n: r.integers(a, b + 1, n))      # uniforme [a, b]
C = lambda v: (lambda r, n: np.full(n, v))                   # constante

# nombre: (N, BLOQUE, MODO, rafaga_rx, pausa_rx, rafaga_tx, pausa_tx)
ESC = {
 "pingpong_1024":       (64*K,  K,    1, C(K),     C(40),      C(K),     C(40)),
 "pingpong_1025":       (40*K+40, 1025, 1, C(K),   C(40),      C(K),     C(300)),
 "pingpong_2048":       (64*K,  2*K,  1, C(K),     C(40),      C(K),     C(300)),
 "pingpong_8192":       (128*K, 8*K,  1, C(K),     C(40),      C(K),     C(300)),
 "pingpong_bloque_32K": (256*K, 32*K, 1, C(K),     C(40),      C(K),     U(1, 500)),
 "bloque_mayor_fifo":   (256*K, 128*K,1, C(K),     U(1, 100),  C(K),     U(1, 500)),
 "pausa_tx_corta":      (128*K, 4*K,  1, C(K),     C(40),      U(1, K),  U(1, 20)),
 "rafagas_tx_1a6":      (32*K,  4*K,  1, C(K),     C(40),      U(1, 6),  U(1, 12)),
 "rafagas_rx_1a6":      (32*K,  4*K,  1, U(1, 6),  U(1, 12),   C(K),     C(100)),
 "duplex_rapido":       (256*K, 0,    0, C(K),     C(4),       C(K),     C(4)),
 "duplex_pc_lenta":     (256*K, 0,    0, C(K),     C(2),       C(K),     U(500, 3000)),
 "duplex_caos":         (256*K, 0,    0, U(1, 64), U(1, 64),   U(1, 64), U(1, 64)),
 "duplex_caos_fino":    (64*K,  0,    0, U(1, 4),  U(1, 6),    U(1, 4),  U(1, 6)),
}
MAXG = 1 << 18

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="ft601"); ap.add_argument("--semillas", type=int, default=2)
    ap.add_argument("--solo", default="")
    a = ap.parse_args()
    src = RAIZ / a.src; fallos = total = palabras = 0
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        subprocess.run(["iverilog", "-g2012", "-s", "tb_ft601_grande", "-o", t/"sim.vvp",
            RAIZ/"sim/tb_ft601_grande.v", *(src/f for f in
            ("ft601.v", "pcileech_ft601.v", "ft601_loopback.v"))], check=True)
        hx = lambda f, v: np.savetxt(t/f, v, fmt="%x")
        for nom, (N, blo, modo, rr, rg, tr, tg) in ESC.items():
            if a.solo not in nom: continue
            for s in range(a.semillas):
                r = np.random.default_rng([s, *nom.encode()])
                d = r.integers(0, 2**32, N, dtype=np.uint32)
                # relleno reconocible: no debe salir nunca
                hx("datos.hex", np.r_[d, np.full(64, 0xDEADDEAD, np.uint32)])
                for f, g in (("rx_rafaga",rr),("rx_pausa",rg),("tx_rafaga",tr),("tx_pausa",tg)):
                    hx(f + ".hex", g(r, MAXG))
                p = subprocess.run(["vvp", "-n", "sim.vvp", f"+N={N}", f"+BLOQUE={blo}", f"+MODO={modo}"],
                                   cwd=t, capture_output=True, text=True, timeout=600)
                m = re.search(r"RES env=(\d+) rec=(\d+) x=(\d+) ciclos=(\d+)", p.stdout)
                if not m: sys.exit(p.stdout + p.stderr)
                env, rec, x, cic = map(int, m.groups())
                L = (t/"salida.hex").read_text().split()
                malX = sum("x" in w or "z" in w for w in L)
                o = np.array([0 if ("x" in w or "z" in w) else int(w, 16) for w in L], dtype=np.uint32)
                ok = len(o) == N and np.array_equal(o, d) and not x and not malX
                total += 1; palabras += N; fallos += not ok
                det = f"{N*4/(cic*10e-9)/1e6:6.1f} MB/s" if ok else ""
                if not ok:
                    n = min(len(o), N); dif = np.flatnonzero(o[:n] != d[:n])
                    det = (f"enviadas={env} recibidas={rec}/{N} "
                           f"primera_mala={dif[0] if len(dif) else n} X={x + malX}")
                print(f"{'OK   ' if ok else 'FALLO'} {nom:20s} semilla={s} {det}", flush=True)
    print(f"\n{total - fallos}/{total} pruebas OK, {palabras:,} palabras")
    return 1 if fallos else 0

if __name__ == "__main__":
    sys.exit(main())
