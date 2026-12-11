#!/usr/bin/env python3
"""
Mide la velocidad del FT601 con varios tamanos y guarda en reporte/:

    velocidad.md    la tabla          velocidad.csv   los mismos numeros, para Excel
    velocidad.png   la grafica        EXPLICACION.md   la explicacion

    python3 medir_velocidad.py
    python3 medir_velocidad.py --explicar    solo rehacer la explicacion, sin medir

Cada numero que regresa la FPGA se compara con el que se mando. Necesita la FPGA
programada (./programar_fpga.sh).
"""
import argparse
import csv
import statistics as st
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from test_ft601_stress_c import conectar, ida_y_vuelta

SAL = Path(__file__).resolve().parent / "reporte"
KB = [4, 16, 64, 128, 256, 512, 1024, 4096, 16384]
TOPE = 200                                  # MB/s por sentido: los 400 del FT601 entre ida y vuelta
nombre = lambda kb: f"{kb} KB" if kb < 1024 else f"{kb // 1024} MB"


def usb():
    """A que velocidad se conecto el USB, segun Linux."""
    for d in Path("/sys/bus/usb/devices").glob("*/idProduct"):
        if d.read_text().strip() == "601f" and (d.parent / "idVendor").read_text().strip() == "0403":
            return f"{int((d.parent / 'speed').read_text()) / 1000:g} Gbit/s"
    return "?"


def medir(f, kb, veces, segundos):
    """Regresa (lista de MB/s por sentido, microsegundos de cada ida y vuelta, palabras, errores)."""
    datos = np.random.default_rng(kb).integers(0, 2**32, kb * 256, dtype="<u4")
    for _ in range(3):
        ida_y_vuelta(f, datos)              # calentamiento
    v, us, palabras, malas = [], [], 0, 0
    for _ in range(veces):
        usb_s, n = 0.0, 0
        while usb_s < segundos:
            t = time.perf_counter()
            y = ida_y_vuelta(f, datos)
            usb_s += time.perf_counter() - t
            n += 1
            malas += int((y != datos).sum())
        palabras += n * len(datos)
        v.append(n * datos.nbytes / usb_s / 1e6)
        us.append(usb_s / n * 1e6)
    return v, st.mean(us), palabras, malas


def grafica(filas):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(sin grafica: falta matplotlib.  sudo apt install python3-matplotlib)")
        return
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10})
    tinta, gris = "#222222", "#666666"
    fig, ax = plt.subplots(figsize=(6.5, 3.8), layout="constrained")
    x = range(len(filas))
    y = [f["media"] for f in filas]
    ax.bar(x, y, width=0.62, color="#257de0")
    for i, v in zip(x, y):
        ax.text(i, v + 3, f"{v:.0f}", ha="center", va="bottom", color=tinta, fontsize=9)
    ax.axhline(TOPE, color=gris, lw=1, ls=(0, (4, 3)))
    ax.text(-0.45, TOPE + 3, f"Máximo teórico: {TOPE} MB/s", color=gris, fontsize=9, va="bottom")
    ax.set_xticks(list(x), [f"{f['pal']:,}\n({f['tam']})" for f in filas], fontsize=8)
    ax.set_ylim(0, 225)
    ax.set_xlabel("Palabras de 32 bits por transferencia (y su tamaño)", color=tinta)
    ax.set_ylabel("MB/s por sentido", color=tinta)
    ax.set_title("Velocidad del FT601 según el tamaño de la transferencia", loc="left", color=tinta, fontsize=11)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=tinta)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#999999")
    fig.savefig(SAL / "velocidad.png", dpi=300, facecolor="white")


def explicar(veces, segundos):
    """Escribe EXPLICACION.md con los numeros de velocidad.csv."""
    with open(SAL / "velocidad.csv", newline="") as h:
        filas = list(csv.DictReader(h))
    tam = [r["tamano"] for r in filas]
    P = [int(r["palabras_32_bits"]) for r in filas]
    B, V, D, T = (np.array([float(r[k]) for r in filas])
                  for k in ("bytes", "MB_s_media", "MB_s_desviacion", "us_ida_y_vuelta"))
    # recta t = t0 + B/v, minimizando el error en porcentaje
    pend, t0 = np.polyfit(B, T, 1, w=1 / T)
    fijo = 100 * t0 / (t0 + pend * B)
    k = int(np.argmax(V))
    mib = f"{int(B[k]) // 2**20} MiB" if B[k] >= 2**20 else f"{int(B[k]) // 1024} KiB"
    equivale = "\n".join(f"| {tam[i]} | {P[i]:,} | {int(B[i]):,} |" for i in range(len(filas)))
    tiempos = "\n".join(f"| {P[i]:,} | {tam[i]} | {T[i]:,.0f} | {fijo[i]:.1f} % | {V[i]:.1f} ± {D[i]:.1f} |"
                        for i in range(len(filas)))
    md = f"""# Explicación del reporte de la FIFO

1. [Qué hace cada `.sh`](#1-qué-hace-cada-sh)
2. [Las banderas de cada script](#2-las-banderas-de-cada-script)
3. [Qué poner en cada parte del reporte](#3-qué-poner-en-cada-parte-del-reporte)
4. [El tamaño: palabras y bytes](#4-el-tamaño-palabras-y-bytes)
5. [Cómo se calcula la velocidad](#5-cómo-se-calcula-la-velocidad)
6. [Por qué cambia con el tamaño](#6-por-qué-cambia-con-el-tamaño)
7. [Texto para el reporte](#7-texto-para-el-reporte)

## 1. Qué hace cada `.sh`

**Para todo el reporte basta con uno:**

```bash
./hacer_reporte.sh
```

Ese llama a los demás, en este orden:

```
hacer_reporte.sh
   ├─ 1. compilar_fpga.sh     solo si cambiaste el Verilog
   ├─ 2. programar_fpga.sh    carga el diseño en la FPGA
   ├─ 3. medir_velocidad.py   ──►  velocidad.md, .csv, .png y este archivo
   ├─ 4. reporte_fpga.sh      ──►  recursos.md
   └─ 5. imagen_rtl.sh        ──►  rtl_1 a rtl_5
```

| Script | Qué hace | Qué saca para el reporte | Tarjeta | Tarda |
|---|---|---|:-:|---:|
| **`hacer_reporte.sh`** | Todo lo de abajo, en orden | **Todo** | Sí | 2 min |
| `medir_velocidad.py` | Manda datos, los recibe y toma el tiempo | **Velocidad y errores** | Sí | 1 min |
| `reporte_fpga.sh` | Le pregunta a Vivado cuánto ocupa el diseño | **LUT, Block RAM, frecuencias y consumo** | No | 30 s |
| `imagen_rtl.sh` | Vivado dibuja los módulos | **Imágenes del RTL** | No | 30 s |
| `programar_fpga.sh` | Carga el diseño en la FPGA | Nada, pero sin él no se puede medir | Sí | 20 s |
| `compilar_fpga.sh` | Convierte el Verilog en el `.bit` | Nada, pero `reporte_fpga.sh` lo necesita | No | 3 min |
| `instalar.sh` | Instala lo necesario en una PC nueva | Nada. Solo se corre una vez | No | 1 min |

Todos se pueden correr solos. `medir_velocidad.py` se corre con `python3 medir_velocidad.py`.

## 2. Las banderas de cada script

Una **bandera** es lo que se escribe después del comando para cambiar lo que hace. **Todas son
opcionales**: si no pones ninguna, se usa el valor normal.

### `medir_velocidad.py`: la velocidad y la gráfica

| Bandera | Qué hace | Normal |
|---|---|---:|
| `--veces 20` | Cuántas mediciones se promedian por cada tamaño (mínimo 2) | 10 |
| `--segundos 1` | Cuánto dura cada medición | 0.3 |
| `--explicar` | Solo vuelve a crear este archivo, sin medir | no |
| `-h` | Muestra la ayuda | |

```bash
python3 medir_velocidad.py                            # lo normal
python3 medir_velocidad.py --veces 20 --segundos 1    # más exacto, tarda unos 3 minutos
```

### `test_ft601_stress_c.py`: la prueba con el controlador en C

| Bandera | Qué hace | Normal |
|---|---|---:|
| `--batches 1000` | Cuántas transferencias hace | 200 |
| `--words 32768` | Palabras de 32 bits en cada transferencia (máximo 67,108,864) | 1,048,576 |
| `--range 0 100` | Manda solo números entre 0 y 100 | todos |
| `--seed 5` | Repite siempre los mismos números | al azar |
| `--progress-every 10` | Muestra el avance cada 10 transferencias | 50 |
| `-h` | Muestra la ayuda | |

```bash
python3 test_ft601_stress_c.py                                  # lo normal
python3 test_ft601_stress_c.py --batches 1000 --words 32768     # 1000 veces, 128 KB cada una
python3 test_ft601_stress_c.py --range 0 100 --seed 5           # números chicos, siempre los mismos
```

### `test_ft601_stress.py`: la prueba de antes, con PyD3XX

| Bandera | Qué hace | Normal |
|---|---|---:|
| `--batches 1000` | Cuántas transferencias hace | te pregunta |
| `--words 1024` | Palabras de 32 bits en cada transferencia (**máximo 32,768**) | 32,768 |
| `--range 0 100` | Manda solo números entre 0 y 100 | todos |
| `--seed 5` | Repite siempre los mismos números | al azar |
| `--progress-every 10` | Muestra el avance cada 10 transferencias | 100 |
| `-h` | Muestra la ayuda | |

```bash
python3 test_ft601_stress.py --batches 1000 --words 1024        # 1000 veces, 4 KB cada una
```

### Los `.sh`

Casi no llevan banderas, se corren solos:

| Script | Qué le puedes poner | Ejemplo |
|---|---|---|
| `programar_fpga.sh` | Otro archivo `.bit` (normal: `build/ft601.bit`) | `./programar_fpga.sh otro.bit` |
| `hacer_reporte.sh` | Nada | `./hacer_reporte.sh` |
| `reporte_fpga.sh` | Nada | `./reporte_fpga.sh` |
| `imagen_rtl.sh` | Nada | `./imagen_rtl.sh` |
| `compilar_fpga.sh` | Nada | `./compilar_fpga.sh` |
| `instalar.sh` | Nada | `./instalar.sh` |

Si Vivado está en otra carpeta, se le dice con `VIVADO=` **antes** del comando. Sirve en todos los que
usan Vivado (todos menos `instalar.sh`):

```bash
VIVADO=/otra/ruta/Vivado/bin/vivado ./hacer_reporte.sh
```

## 3. Qué poner en cada parte del reporte

| Parte de tu reporte | Archivo de `reporte/` | Quién lo hace |
|---|---|---|
| **Arquitectura: cómo está hecho el diseño** | **`ARQUITECTURA.md`** (trae un texto para copiar) | Escrito a mano |
| Diagrama del diseño | **`rtl_1_modulos.png`** | `imagen_rtl.sh` |
| Cómo es la FIFO por dentro | `rtl_3_fifo.png` | `imagen_rtl.sh` |
| Cómo se midió | La sección 7 de este archivo | `medir_velocidad.py` |
| **Gráfica de velocidad** | **`velocidad.png`** | `medir_velocidad.py` |
| **Tabla de velocidad y errores** | **`velocidad.md`** (o `.csv` para Excel) | `medir_velocidad.py` |
| Recursos, frecuencias y consumo | `recursos.md` | `reporte_fpga.sh` |
| Anexos | `rtl_2`, `rtl_4` y `rtl_5` | `imagen_rtl.sh` |

## 4. El tamaño: palabras y bytes

El FT601 tiene un bus de **32 bits**, así que cada dato es una **palabra de 32 bits**, o sea 4 bytes:

```
 ┌────────┬────────┬────────┬────────┐
 │ 8 bits │ 8 bits │ 8 bits │ 8 bits │  =  32 bits  =  4 bytes  =  1 palabra
 └────────┴────────┴────────┴────────┘

 bytes = palabras × 4
```

Los 4 bytes **llegan juntos**, una palabra por ciclo de reloj. La FPGA no tiene que armarla.

| En la gráfica | Palabras de 32 bits | Bytes |
|---:|---:|---:|
{equivale}

Aquí 1 KB = 1024 bytes. En la FIFO de la FPGA caben **32,768 palabras** (128 KB). Se puede mandar más
porque **se lee al mismo tiempo que se manda**, así que la FIFO se va vaciando.

**¿Dónde se cambia?**

| Script | Dónde | Se da en |
|---|---|---|
| `medir_velocidad.py` (la gráfica) | `KB = [4, 16, 64, ...]` | KB (1 KB = 256 palabras) |
| `test_ft601_stress_c.py` | `--words 1024` | palabras |
| `test_ft601_stress.py` | `--words 1024` o `WORDS_PER_BATCH` | palabras (máximo 32,768) |

## 5. Cómo se calcula la velocidad

### Qué se mide

```
      ┌── empieza el cronómetro                    se detiene ──┐
      ▼                                                         ▼
 PC   manda las palabras ─────────►
                  FPGA las guarda en la FIFO y las regresa
 PC        ◄────────────── recibe las mismas palabras
      ├──────────────────────── tiempo ─────────────────────────┤
```

El tiempo **no cuenta** generar los números ni revisarlos. Sí cuenta lo que tarda Python en arrancar
cada transferencia.

### La fórmula

```
                          palabras × 4 bytes
 velocidad por sentido = ────────────────────
                                tiempo
```

Los bytes se cuentan **una sola vez**, aunque vayan y regresen. Por eso se dice "por sentido".

**Ejemplo con {P[k]:,} palabras ({tam[k]}):**

```
 bytes     = {P[k]:,} palabras × 4 = {int(B[k]):,} bytes
 tiempo    = {T[k] / 1e6:.6f} s

 velocidad = {int(B[k]):,} / {T[k] / 1e6:.6f} = {B[k] / T[k] * 1e6:,.0f} bytes/s
           = {V[k]:.1f} MB/s por sentido
```

En la velocidad, 1 MB/s = 1,000,000 bytes por segundo.

### Cada barra de la gráfica

1. Se hacen 3 transferencias de calentamiento, que no se cuentan.
2. Se repite la transferencia durante {segundos:g} s o más, y se calcula la velocidad.
3. Eso se hace **{veces} veces**. La barra es el **promedio**.
4. También se saca la **desviación estándar**: el número después del ±, que dice qué tanto varía.

Además se revisa que **cada palabra** que regresó sea igual a la que se mandó. Así se cuentan los errores.

### El máximo teórico: {TOPE} MB/s

```
 32 bits × 100,000,000 ciclos/s = 3,200,000,000 bits/s
 3,200,000,000 / 8 bits         = 400 MB/s
 400 / 2 (ida y vuelta)         = {TOPE} MB/s por sentido
```

Se divide entre 2 porque el FT601 tiene **un solo bus**: o manda o recibe, y todo lo que va regresa.

```
 aprovechamiento = {V[k]:.1f} / {TOPE} × 100 = {100 * V[k] / TOPE:.1f} %
```

## 6. Por qué cambia con el tamaño

Cada transferencia tiene un **tiempo fijo de unos {t0:.0f} µs** (prepararla, avisarle al USB, esperar).
Cuesta lo mismo mandando pocas palabras que muchas:

| Palabras | Tamaño | Tiempo (µs) | De eso, tiempo fijo (aprox.) | MB/s por sentido |
|---:|---:|---:|---:|---:|
{tiempos}

Con {P[0]:,} palabras, el {fijo[0]:.0f} % del tiempo es espera. Con {P[-1]:,} casi no se nota. Por eso
**conviene mandar muchas palabras juntas**.

El tiempo fijo se obtuvo ajustando una recta a las mediciones: `tiempo = tiempo fijo + bytes / velocidad`.

## 7. Texto para el reporte

> Para medir la velocidad de comunicación se implementó en la FPGA una prueba de eco (*loopback*): la
> PC envía bloques de palabras aleatorias de 32 bits, la FPGA las almacena en una FIFO de 32,768 palabras
> y las devuelve. El envío y la recepción se realizan de forma simultánea. Se probaron bloques de
> {P[0]:,} a {P[-1]:,} palabras. La velocidad por sentido se calculó como el cociente entre los bytes
> enviados (cuatro por palabra) y el tiempo transcurrido desde el inicio del envío hasta la recepción
> completa. Para cada tamaño de bloque se realizaron {veces} mediciones y se reporta la media con su
> desviación estándar. La velocidad máxima fue de {V[k]:.1f} ± {D[k]:.1f} MB/s por sentido, con bloques de
> {P[k]:,} palabras ({mib}), lo que equivale al {100 * V[k] / TOPE:.1f} % del máximo teórico de {TOPE} MB/s. La velocidad
> aumenta con el tamaño del bloque porque cada transferencia tiene un costo fijo de aproximadamente
> {t0:.0f} µs, independiente de la cantidad de datos.

En ese texto, MB = 10⁶ bytes y MiB = 2²⁰ bytes, que es la forma correcta de escribirlo en un reporte.

---
*Este archivo lo genera `medir_velocidad.py` con las últimas mediciones. Si lo editas, se pierde al volver a
medir: cópialo antes.*
"""
    (SAL / "EXPLICACION.md").write_text(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--veces", type=int, default=10, help="mediciones por tamano (10)")
    ap.add_argument("--segundos", type=float, default=0.3, help="duracion de cada medicion (0.3)")
    ap.add_argument("--explicar", action="store_true", help="solo rehacer EXPLICACION.md, sin medir")
    a = ap.parse_args()
    if a.explicar:
        if not (SAL / "velocidad.csv").exists():
            ap.error("todavia no hay mediciones: corre primero python3 medir_velocidad.py")
        explicar(a.veces, a.segundos)
        print(f"Listo: {SAL}/EXPLICACION.md")
        return 0
    if a.veces < 2 or a.segundos <= 0:
        ap.error("--veces debe ser 2 o mas, y --segundos mayor que 0")
    SAL.mkdir(exist_ok=True)
    try:
        f = conectar()
    except RuntimeError as e:
        print(f"ERROR: {e}")
        return 1
    filas, palabras, malas = [], 0, 0
    print(f"{'Palabras':>10}  {'Tamaño':>8}  {'MB/s por sentido':>17}  {'Ida y vuelta':>13}  Errores")
    try:
        for kb in KB:
            v, us, p, m = medir(f, kb, a.veces, a.segundos)
            palabras += p
            malas += m
            r = dict(tam=nombre(kb), bytes=kb * 1024, pal=kb * 256, media=st.mean(v), desv=st.stdev(v), min=min(v), max=max(v),
                     us=us, errores=m)
            filas.append(r)
            print(f"{r['pal']:>10,}  {r['tam']:>8}  {r['media']:9.1f} ± {r['desv']:4.1f}  {us:10.0f} µs  {m}", flush=True)
    except RuntimeError as e:
        print(f"ERROR: {e}")
        return 1
    finally:
        f.cerrar()

    with open(SAL / "velocidad.csv", "w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["tamano", "palabras_32_bits", "bytes", "MB_s_media", "MB_s_desviacion", "MB_s_min", "MB_s_max", "us_ida_y_vuelta", "errores"])
        for r in filas:
            w.writerow([r["tam"], r["pal"], r["bytes"], *(f"{r[k]:.4f}" for k in ("media", "desv", "min", "max", "us")), r["errores"]])
    mejor = max(filas, key=lambda r: r["media"])
    md = [
        "# Velocidad del FT601 con la FIFO", "",
        f"Medido el {datetime.now():%Y-%m-%d %H:%M}. USB conectado a {usb()}.", "",
        "La PC manda números al azar, la FPGA los guarda en su FIFO y los regresa. Se manda y se lee al mismo "
        "tiempo, y se compara cada número.", "",
        "| Dato | Valor |", "|---|---:|",
        f"| **Velocidad máxima medida, por sentido** | **{mejor['media']:.1f} MB/s** |",
        f"| Ida + vuelta | {2 * mejor['media']:.1f} MB/s |",
        f"| Máximo teórico por sentido | {TOPE} MB/s |",
        f"| Aprovechamiento del bus | {100 * mejor['media'] / TOPE:.1f} % |",
        f"| Palabras de 32 bits comprobadas | {palabras:,} |",
        f"| Palabras con error | {malas:,} |", "",
        "## Según el tamaño de la transferencia", "",
        "| Palabras de 32 bits | Tamaño | MB/s por sentido | Desviación | Mínimo | Máximo | Ida y vuelta (µs) | Errores |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
        *(f"| {r['pal']:,} | {r['tam']} | {r['media']:.1f} | {r['desv']:.1f} | {r['min']:.1f} | {r['max']:.1f} | {r['us']:,.0f} | {r['errores']} |"
          for r in filas), "",
        f"Media de {a.veces} mediciones de {a.segundos:g} s o más. Desviación estándar muestral. 1 MB/s = 10⁶ bytes/s; en los tamaños, 1 KB = 1024 "
        "bytes, y 1 palabra = 4 bytes. El tiempo es solo de USB + FPGA: no cuenta generar los números ni compararlos.", "",
        "**Máximo teórico:** 32 bits × 100 MHz = 400 MB/s. Como el bus es compartido y todo lo que va regresa, "
        "quedan 200 MB/s por sentido.", "",
        "![Velocidad](velocidad.png)", ""]
    (SAL / "velocidad.md").write_text("\n".join(md))
    grafica(filas)
    explicar(a.veces, a.segundos)
    print(f"\nMáximo: {mejor['media']:.1f} MB/s por sentido.  {palabras:,} palabras, {malas:,} errores")
    print(f"Guardado en {SAL}/velocidad.md, .csv y .png, y EXPLICACION.md")
    return 1 if malas else 0


if __name__ == "__main__":
    sys.exit(main())
