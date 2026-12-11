# Explicación del reporte de la FIFO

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
| 4 KB | 1,024 | 4,096 |
| 16 KB | 4,096 | 16,384 |
| 64 KB | 16,384 | 65,536 |
| 128 KB | 32,768 | 131,072 |
| 256 KB | 65,536 | 262,144 |
| 512 KB | 131,072 | 524,288 |
| 1 MB | 262,144 | 1,048,576 |
| 4 MB | 1,048,576 | 4,194,304 |
| 16 MB | 4,194,304 | 16,777,216 |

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

**Ejemplo con 4,194,304 palabras (16 MB):**

```
 bytes     = 4,194,304 palabras × 4 = 16,777,216 bytes
 tiempo    = 0.092760 s

 velocidad = 16,777,216 / 0.092760 = 180,867,581 bytes/s
           = 180.9 MB/s por sentido
```

En la velocidad, 1 MB/s = 1,000,000 bytes por segundo.

### Cada barra de la gráfica

1. Se hacen 3 transferencias de calentamiento, que no se cuentan.
2. Se repite la transferencia durante 0.3 s o más, y se calcula la velocidad.
3. Eso se hace **10 veces**. La barra es el **promedio**.
4. También se saca la **desviación estándar**: el número después del ±, que dice qué tanto varía.

Además se revisa que **cada palabra** que regresó sea igual a la que se mandó. Así se cuentan los errores.

### El máximo teórico: 200 MB/s

```
 32 bits × 100,000,000 ciclos/s = 3,200,000,000 bits/s
 3,200,000,000 / 8 bits         = 400 MB/s
 400 / 2 (ida y vuelta)         = 200 MB/s por sentido
```

Se divide entre 2 porque el FT601 tiene **un solo bus**: o manda o recibe, y todo lo que va regresa.

```
 aprovechamiento = 180.9 / 200 × 100 = 90.4 %
```

## 6. Por qué cambia con el tamaño

Cada transferencia tiene un **tiempo fijo de unos 165 µs** (prepararla, avisarle al USB, esperar).
Cuesta lo mismo mandando pocas palabras que muchas:

| Palabras | Tamaño | Tiempo (µs) | De eso, tiempo fijo (aprox.) | MB/s por sentido |
|---:|---:|---:|---:|---:|
| 1,024 | 4 KB | 192 | 87.8 % | 21.4 ± 0.7 |
| 4,096 | 16 KB | 247 | 64.2 % | 66.3 ± 0.3 |
| 16,384 | 64 KB | 545 | 31.0 % | 120.1 ± 0.4 |
| 32,768 | 128 KB | 917 | 18.3 % | 142.9 ± 0.1 |
| 65,536 | 256 KB | 1,654 | 10.1 % | 158.5 ± 0.2 |
| 131,072 | 512 KB | 3,130 | 5.3 % | 167.5 ± 0.2 |
| 262,144 | 1 MB | 6,025 | 2.7 % | 174.0 ± 0.2 |
| 1,048,576 | 4 MB | 23,444 | 0.7 % | 178.9 ± 0.2 |
| 4,194,304 | 16 MB | 92,760 | 0.2 % | 180.9 ± 0.3 |

Con 1,024 palabras, el 88 % del tiempo es espera. Con 4,194,304 casi no se nota. Por eso
**conviene mandar muchas palabras juntas**.

El tiempo fijo se obtuvo ajustando una recta a las mediciones: `tiempo = tiempo fijo + bytes / velocidad`.

## 7. Texto para el reporte

> Para medir la velocidad de comunicación se implementó en la FPGA una prueba de eco (*loopback*): la
> PC envía bloques de palabras aleatorias de 32 bits, la FPGA las almacena en una FIFO de 32,768 palabras
> y las devuelve. El envío y la recepción se realizan de forma simultánea. Se probaron bloques de
> 1,024 a 4,194,304 palabras. La velocidad por sentido se calculó como el cociente entre los bytes
> enviados (cuatro por palabra) y el tiempo transcurrido desde el inicio del envío hasta la recepción
> completa. Para cada tamaño de bloque se realizaron 10 mediciones y se reporta la media con su
> desviación estándar. La velocidad máxima fue de 180.9 ± 0.3 MB/s por sentido, con bloques de
> 4,194,304 palabras (16 MiB), lo que equivale al 90.4 % del máximo teórico de 200 MB/s. La velocidad
> aumenta con el tamaño del bloque porque cada transferencia tiene un costo fijo de aproximadamente
> 165 µs, independiente de la cantidad de datos.

En ese texto, MB = 10⁶ bytes y MiB = 2²⁰ bytes, que es la forma correcta de escribirlo en un reporte.

---
*Este archivo lo genera `medir_velocidad.py` con las últimas mediciones. Si lo editas, se pierde al volver a
medir: cópialo antes.*
