# Prueba del FT601 con la FPGA Artix-7 75T

La PC manda números por USB 3, la FPGA los guarda en su FIFO y los regresa. Sirve para comprobar que
no se pierde nada y para medir la velocidad.

```
PC ──USB──► FT601 ──► FPGA (FIFO) ──► FT601 ──USB──► PC
```

| Resultado | Valor |
|---|---:|
| **Velocidad máxima, por sentido** (mandando 16 MB) | **180.9 MB/s** |
| Máximo teórico, por sentido | 200 MB/s |
| Palabras con error | **0** de 943 millones |

![Velocidad según el tamaño](reporte/velocidad.png)

## Lo más usado

```bash
cd ~/ft601_data_test_fifo
```

| Quiero... | Comando |
|---|---|
| Instalar todo en una PC nueva | `./instalar.sh` |
| Cargar el diseño en la FPGA | `./programar_fpga.sh` |
| Probar que todo funcione | `python3 test_ft601_stress_c.py` |
| **Hacer el reporte** | **`./hacer_reporte.sh`** |
| Volver a compilar, si cambié el Verilog | `./compilar_fpga.sh` |

## En una PC nueva o recién formateada

**1. Trae esta carpeta** desde tu USB, o bájala de GitHub:

```bash
sudo apt install git
git clone https://github.com/ral298/ft601_data_test_fifo.git
```

**2. Instala todo con un solo comando:**

```bash
cd ~/ft601_data_test_fifo
./instalar.sh
```

Te pedirá tu clave. Hace esto:

| Paso | Qué hace |
|:-:|---|
| 1 | Instala `gcc`, `libusb`, `python3` y `numpy`, si faltan |
| 2 | Da permiso para usar el FT601 sin `sudo` |
| 3 | Compila `lib/libft601.so` |
| 4 | Revisa si el FT601 está conectado |

Lo puedes correr las veces que quieras: lo que ya está, se lo salta.

**3. Instala Vivado** por tu cuenta, porque se baja con tu cuenta de AMD. Se ocupa para
programar la FPGA, compilar y hacer el reporte. Debe quedar en `/tools/Xilinx/2025.1`; si lo pones en otro lado:

```bash
VIVADO=/otra/ruta/Vivado/bin/vivado ./programar_fpga.sh
```

## Uso diario

```bash
./programar_fpga.sh                  # cada vez que prendes la tarjeta
python3 test_ft601_stress_c.py       # la prueba
```

| Bandera | Qué hace | Normal |
|---|---|---:|
| `--batches 1000` | Cuántas transferencias hace | 200 |
| `--words 32768` | Palabras de 32 bits en cada una | 1,048,576 |
| `--range 0 100` | Solo números entre 0 y 100 | todos |
| `--seed 5` | Repite siempre los mismos números | al azar |
| `--progress-every 10` | Cada cuántas transferencias muestra el avance | 50 |

Una palabra son **32 bits, o sea 4 bytes**. Por ejemplo, `--words 32768` manda 32,768 × 4 = 131,072
bytes (128 KB). **Entre más palabras, más rápido.**

Las banderas de los demás scripts están en [`reporte/EXPLICACION.md`](reporte/EXPLICACION.md).

## Hacer el reporte

Con la tarjeta conectada:

```bash
./hacer_reporte.sh
```

Tarda unos 2 minutos y lo deja todo en `reporte/`. Si cambiaste el Verilog, o acabas de bajar la carpeta
de GitHub, primero compila (3 minutos más).

| Archivo de `reporte/` | Qué es | Para sacar solo eso |
|---|---|---|
| [`EXPLICACION.md`](reporte/EXPLICACION.md) | **Empieza por aquí:** qué hace cada script, cómo se calcula la velocidad y un texto para copiar | `python3 medir_velocidad.py` |
| [`ARQUITECTURA.md`](reporte/ARQUITECTURA.md) | **Cómo está hecho el diseño**, parte por parte, y qué hace cada pin | No se genera, está escrito a mano |
| [`FT601_EXPLICADO.md`](reporte/FT601_EXPLICADO.md) | Los pines del FT601 y qué pasa en cada ciclo | No se genera, está escrito a mano |
| [`velocidad.md`](reporte/velocidad.md), `.csv` y `.png` | Tabla y gráfica de velocidad. El `.csv` abre en Excel | `python3 medir_velocidad.py` |
| [`recursos.md`](reporte/recursos.md) | LUT, Block RAM, frecuencias y consumo | `./reporte_fpga.sh` (lo guarda en `REPORTE_FPGA.md`) |
| `rtl_1` a `rtl_5` (`.png` y `.svg`) | Imágenes del RTL | `./imagen_rtl.sh` |

Todos, menos `ARQUITECTURA.md` y `FT601_EXPLICADO.md`, se vuelven a crear cada vez. Si editas alguno, guárdalo con otro nombre.

La imagen general del diseño:

![RTL de los módulos](reporte/rtl_1_modulos.png)

## Las dos versiones

| | Con C (nueva) | Con PyD3XX (la de antes) |
|---|---|---|
| Programa | `test_ft601_stress_c.py` | `test_ft601_stress.py` |
| Usa | `lib/libft601.so` | La librería de FTDI |
| Manda y lee | **Al mismo tiempo** | Primero manda, luego lee |
| Solo USB + FPGA | **179 MB/s** por sentido | 148 MB/s por sentido |
| Contando generar y comparar | **172 MB/s** | 132 MB/s |

El máximo posible es **200 MB/s por sentido**: el FT601 da 400, y aquí se reparten entre ida y vuelta.

La versión de antes además necesita `pip install PyD3XX`. **No corras las dos a la vez.**

## ¿De dónde salió `libft601.so`?

Se compila de **`lib/ft601.c`**, que se hizo para este proyecto. Si se borra, `./instalar.sh` lo
vuelve a crear.

No lo confundas con **`libftd3xx.so`** (en `linux-x86_64/`): esa es la de FTDI, la que bajaste de su
página. La versión con C **no la usa**.

## Qué hay en la carpeta

| Archivo | Qué es |
|---|---|
| **Para correr** | |
| `instalar.sh` | Instala y compila todo lo de la versión con C |
| `programar_fpga.sh` | Carga el diseño en la FPGA |
| `compilar_fpga.sh` | Vuelve a compilar el Verilog |
| `test_ft601_stress_c.py` | La prueba con C |
| `test_ft601_stress.py` | La prueba de antes |
| **Para el reporte** | |
| **`hacer_reporte.sh`** | Hace todo el reporte |
| `medir_velocidad.py` | Mide la velocidad y hace la gráfica |
| `reporte_fpga.sh` | Saca recursos, frecuencias y consumo |
| `imagen_rtl.sh` | Saca las imágenes del RTL |
| `reporte/` | Aquí queda todo el reporte |
| **El código** | |
| `ft601/` | El Verilog |
| `lib/ft601.c` | El controlador USB, en C |
| `lib/libft601.so` | Lo mismo, ya compilado |
| `lib/ft601_c.py` | Lo conecta con Python |
| `sim/` | La simulación de la FIFO |
| `build/` | Lo que genera Vivado, como `ft601.bit` |
| **Otros** | |
| `RESUMEN_CAMBIOS.md` | Qué se corrigió y por qué |
| `respaldo_v2/`, `respaldo_original/` | Versiones anteriores |

## Usarlo en tu propio programa

Guárdalo en esta carpeta:

```python
import sys, threading
sys.path.insert(0, "lib")
import numpy as np
from ft601_c import Ft601

f = Ft601()                                    # abrir
datos = np.arange(1 << 20, dtype="<u4")        # lo que mandas
y = np.zeros(1 << 20, "<u4")                   # donde guardas lo que regresa

h = threading.Thread(target=f.leer, args=(y,))
h.start()                                      # leer en un hilo...
f.escribir(datos)                              # ...mientras mandas
h.join()
f.cerrar()

print((y == datos).all())                      # True
```

Lee **mientras mandas**: si primero mandas todo, la FIFO se llena (32,768 palabras) y se detiene.

## Si algo falla

| Mensaje | Qué hacer |
|---|---|
| `Falta libft601.so` | `./instalar.sh` |
| `No se detecto el FT601` | Revisa el cable y corre `./programar_fpga.sh` |
| `No se pudo abrir el FT601` | Cierra el otro programa que lo usa. En una PC nueva, desconecta y conecta el cable |
| `Fallo la lectura` o `la FPGA no recibe` | `./programar_fpga.sh`: la FPGA trae otro diseño, o está apagada |
| `no encuentro Vivado` | Instálalo, o indica dónde está (ver arriba) |
| `sin grafica: falta matplotlib` | `sudo apt install python3-matplotlib` |
| `no se pudo instalar: ... xvfb` | `sudo apt install xvfb`. Vivado lo usa para dibujar el RTL |
| `No such file or directory` al correr un script | Primero entra a la carpeta: `cd ~/ft601_data_test_fifo` |
