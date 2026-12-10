#!/usr/bin/env python3
"""Da formato a los reportes de Vivado. No ejecutar directo: usar ./reporte_fpga.sh"""
import csv, re, sys
from datetime import datetime
from pathlib import Path

tmp, raiz = Path(sys.argv[1]), Path(sys.argv[2])
leer = lambda p: p.read_text(errors="replace") if p.exists() else ""

def fila(rpt, nombre):
    """(usado, disponible, %) de una fila de report_utilization."""
    m = re.search(rf"^\| *{re.escape(nombre)} *\|(.*)\|\s*$", rpt, re.M)
    if not m: return None
    c = [x.strip() for x in m.group(1).split("|")]
    return int(c[0]), int(c[3]), float(c[4])

def dato(rpt, nombre):
    m = re.search(rf"^\| *{re.escape(nombre)} *\| *([^|]*?) *\|", rpt, re.M)
    return m.group(1) if m else "-"

def resumen(t):
    m = re.search(r"Design Timing Summary.*?WNS\(ns\)[^\n]*\n[ -]+\n\s*([^\n]+)", t, re.S)
    return m.group(1).split() if m else []

util, pot, mod, tim = (leer(tmp / f) for f in
    ("utilizacion.rpt", "potencia.rpt", "modulos.rpt", "timing.rpt"))
impl = raiz / "ft601/ft601.runs/impl_1"
util0, pot0, tim0 = (leer(impl / f"ft601_{f}.rpt") for f in
    ("utilization_placed", "power_routed", "timing_summary_routed"))

bloques = []     # ("h", texto) | ("p", texto) | ("t", encabezado, filas)
h = lambda s: bloques.append(("h", s))
p = lambda s: bloques.append(("p", s))
t = lambda enc, filas: bloques.append(("t", enc, [[str(x) for x in f] for f in filas]))
n = lambda x: f"{x:,}"

# ---- Recursos ---------------------------------------------------------------
h("1. Recursos usados")
REC = [("Slice LUTs", "LUT"), ("LUT as Logic", "  - como lógica"),
       ("LUT as Memory", "  - como memoria"), ("Slice Registers", "Flip-flops"),
       ("Slice", "Slices"), ("Block RAM Tile", "Block RAM (36 Kb)"), ("DSPs", "DSP"),
       ("Bonded IOB", "Pines de E/S"), ("BUFGCTRL", "Buffers de reloj (BUFG)"),
       ("MMCME2_ADV", "MMCM"), ("PLLE2_ADV", "PLL")]
filas = []
for k, nom in REC:
    f, f0 = fila(util, k), fila(util0, k)
    if f: filas.append([nom, n(f[0]), n(f[1]), f"{f[2]:.2f}%", f"{f0[2]:.2f}%" if f0 else "-"])
t(["Recurso", "Usado", "Disponible", "% usado", "% antes"], filas)
p('"% antes" es la compilación del proyecto en ft601.runs/impl_1.')

h("2. Recursos por módulo")
M = {}
for l in mod.splitlines():
    m = re.match(r"^\| (  )?(\S+) +\|", l)
    if m:
        c = [x.strip() for x in l.strip("|").split("|")]
        if len(c) == 10 and c[2].isdigit():
            M[c[0]] = [int(x) for x in (c[2], c[6], c[7])]
NOM = {"i_pcileech_ft601": "Controlador FT601", "loop": "FIFO de loopback",
       "(ft601)": "Top (ft601.v)", "u_ila_0": "Depuración: ILA 0",
       "u_ila_1": "Depuración: ILA 1", "dbg_hub": "Depuración: dbg_hub"}
filas = [[v, *map(n, M[k])] for k, v in NOM.items() if k in M]
if "ft601" in M: filas.append(["TOTAL", *map(n, M["ft601"])])
t(["Módulo", "LUT", "Flip-flops", "Block RAM"], filas)
dep = [k for k in ("u_ila_0", "u_ila_1", "dbg_hub") if k in M]
if dep and "ft601" in M:
    s = [sum(M[k][i] for k in dep) for i in range(3)]; tot = M["ft601"]
    p(f"La depuración (ILA) ocupa el {100*s[0]/tot[0]:.0f}% de las LUT y el "
      f"{100*s[1]/tot[1]:.0f}% de los flip-flops usados. Sin ella, el diseño son "
      f"{n(tot[0]-s[0])} LUT, {n(tot[1]-s[1])} flip-flops y {tot[2]-s[2]} Block RAM.")

# ---- Frecuencias ------------------------------------------------------------
h("3. Relojes y frecuencias")
NR = {"net_clk": "clk (sistema)", "net_ft601_clk": "ft601_clk (bus FT601)"}
fl = lambda s: float(s) if s else None
x3 = lambda v: f"{v:.3f} ns" if v is not None else "-"
rel, filas = {}, []
for nom, per, wns, whs, ws_int, ws_ent, ws_sal in csv.reader(open(tmp / "relojes.csv")):
    r = dict(per=float(per), wns=fl(wns), whs=fl(whs), int=fl(ws_int), ent=fl(ws_ent), sal=fl(ws_sal))
    rel[nom] = r
    fmax = f"{1000/(r['per']-r['int']):.1f} MHz" if r["int"] is not None else "-"
    filas.append([NR.get(nom, "TCK (JTAG, depuración)" if "TCK" in nom else nom),
                  f"{1000/r['per']:.1f} MHz", fmax, x3(r["wns"]), x3(r["whs"])])
t(["Reloj", "Frecuencia", "Máx. interna", "Margen setup", "Margen hold"], filas)
p('"Frecuencia" es la definida en el .xdc, no una medición. "Máx. interna" es la que '
  "aguantaría la lógica entre registros, sin contar los pines.")
R = resumen(tim); R0 = resumen(tim0)
if R:
    ok = float(R[0]) >= 0 and float(R[4]) >= 0 and float(R[8]) >= 0
    t(["Timing global", "Ahora", "Antes"], [
        ["¿Cumple?", "Sí" if ok else "NO", ("Sí" if R0 and float(R0[0]) >= 0 else "NO") if R0 else "-"],
        ["WNS (peor setup)", f"{R[0]} ns", f"{R0[0]} ns" if R0 else "-"],
        ["WHS (peor hold)", f"{R[4]} ns", f"{R0[4]} ns" if R0 else "-"],
        ["Rutas que fallan", R[2], R0[2] if R0 else "-"]])
ini, fin, sl = leer(tmp / "critico.csv").strip().split(",")
p(f"Ruta más justa: {ini} -> {fin} (margen {float(sl):.3f} ns).")
f6 = rel.get("net_ft601_clk")
if f6 and None not in (f6["int"], f6["sal"], f6["ent"]):
    p(f"En ft601_clk el margen es de {f6['sal']:.3f} ns en pines de salida, {f6['ent']:.3f} ns "
      f"en pines de entrada y {f6['int']:.3f} ns en la lógica interna.")

# ---- Ancho de banda ---------------------------------------------------------
h("4. Ancho de banda teórico del bus FT601")
if f6:
    mhz = 1000 / f6["per"]; bw = mhz * 4
    t(["Concepto", "Valor"], [["Ancho del bus", "32 bits"], ["Reloj", f"{mhz:.0f} MHz"],
        ["Un solo sentido", f"{bw:.0f} MB/s"], ["Loopback (ida y vuelta), por sentido", f"{bw/2:.0f} MB/s"]])
    p("La velocidad real se mide con: python3 test_ft601_stress.py --batches 10000")

# ---- Potencia ---------------------------------------------------------------
h("5. Potencia estimada")
t(["Concepto", "Ahora", "Antes"], [[nom, f"{dato(pot,k)} {u}", f"{dato(pot0,k)} {u}" if pot0 else "-"]
    for k, nom, u in (("Total On-Chip Power (W)", "Total", "W"), ("Dynamic (W)", "Dinámica", "W"),
                      ("Device Static (W)", "Estática", "W"), ("Junction Temperature (C)", "Temperatura del chip", "°C"))])
p(f"Es una estimación de Vivado (confianza: {dato(pot,'Confidence Level')}), no una medición.")

# ---- Salida -----------------------------------------------------------------
m = re.search(r"Device\s*:\s*(\S+)", util); disp = m.group(1) if m else "-"
m = re.search(r"Vivado v\.?(\S+)", util); ver = m.group(1) if m else "-"
dcp = raiz / "build/ft601_routed.dcp"
gen = [("FPGA", disp), ("Vivado", ver),
       ("Diseño compilado", f"{datetime.fromtimestamp(dcp.stat().st_mtime):%Y-%m-%d %H:%M}"),
       ("Reporte generado", f"{datetime.now():%Y-%m-%d %H:%M}")]

def tabla(enc, filas, md):
    w = [max(len(r[i]) for r in [enc] + filas) for i in range(len(enc))]
    f = lambda r: "| " + " | ".join(c.ljust(w[i]) if i == 0 else c.rjust(w[i]) for i, c in enumerate(r)) + " |"
    if md:
        sep = "|" + "|".join(("-" * (w[i] + 2)) if i == 0 else ("-" * (w[i] + 1) + ":") for i in range(len(w))) + "|"
        return "\n".join([f(enc), sep, *map(f, filas)])
    b = "+" + "+".join("-" * (x + 2) for x in w) + "+"
    return "\n".join([b, f(enc), b, *map(f, filas), b])

def generar(md):
    o = ["# Reporte de la FPGA" if md else "REPORTE DE LA FPGA\n" + "=" * 18, ""]
    o += [(f"- **{a}:** {b}" if md else f"{a + ':':18s} {b}") for a, b in gen] + [""]
    for b in bloques:
        if b[0] == "h": o += [f"## {b[1]}" if md else b[1] + "\n" + "-" * len(b[1]), ""]
        elif b[0] == "p":
            s = b[1]
            if md:
                s = re.sub(r"(python3 \S+\.py[^\n]*)$", r"`\1`", s)
                s = re.sub(r"Ruta más justa: (\S+) -> (\S+)", r"Ruta más justa: `\1` → `\2`", s)
            o += [s, ""]
        else: o += [tabla(b[1], b[2], md), ""]
    fin = ["build/utilizacion.rpt", "build/modulos.rpt", "build/timing.rpt", "build/potencia.rpt"]
    o += ["## Detalle completo" if md else "Detalle completo\n----------------", ""]
    o += [f"- `{x}`" if md else f"  {x}" for x in fin]
    o += ["", "Para regenerarlo: `./reporte_fpga.sh`" if md else "Para regenerarlo: ./reporte_fpga.sh", ""]
    return "\n".join(o)

(raiz / "REPORTE_FPGA.txt").write_text(generar(False))
(raiz / "REPORTE_FPGA.md").write_text(generar(True))
print(generar(False))
print("Guardado en REPORTE_FPGA.txt y REPORTE_FPGA.md")
