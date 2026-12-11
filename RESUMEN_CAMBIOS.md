# Resumen de cambios: loopback FT601 + FPGA 75T

Comparación entre `respaldo_original/` (antes) y los archivos actuales (ahora).

Para entender el diseño completo, lee [`reporte/ARQUITECTURA.md`](reporte/ARQUITECTURA.md).

| | Antes | Ahora |
|---|---|---|
| Velocidad con verificación | 5.2 MB/s | **~135 MB/s** |
| Solo USB + FPGA, por sentido | ~31 MB/s | **~150 MB/s** |
| Bloque máximo | 1024 palabras (4 KB) | **32768 palabras (128 KB)** |
| Tamaño de la FIFO | 2048 palabras, en flip-flops | 32768 palabras, en Block RAM |
| Flip-flops usados | 69,236 (73%) | 3,628 (4%) |
| Block RAM usada | 8 de 105 | 40 de 105 |

Eran **dos problemas distintos**:

1. **Python era lento.** El 83% del tiempo se iba en generar y comparar datos, no en el USB.
2. **El Verilog perdía datos** después de la palabra 1024. Por eso no se podían usar
   bloques grandes, que son los que dan velocidad: cada ida y vuelta por USB cuesta unos
   120 µs, lleves 4 bytes o 4 KB.

---

## 1. Verilog

Cambiaron tres archivos de `ft601/`:

| Archivo | Qué se cambió |
|---|---|
| `pcileech_ft601.v` | Envío hacia la PC y freno de la recepción (cambios 1, 2, 3 y 4) |
| `ft601_loopback.v` | FIFO en Block RAM, más grande, con aviso de "casi llena" (cambios 3 y 5) |
| `ft601.v` | Solo el cable `fifo_rx_ok` que une a los dos anteriores (cambio 3) |

### Cambio 1. Se perdían 4 palabras (el bug principal)

**Archivo:** `pcileech_ft601.v:106`

El FT601 sube `TXE_N` para decir "espera, estoy lleno", por ejemplo al llegar a 4096 bytes.
Si la espera duraba 15 ciclos (150 ns), el código **borraba la cola de salida**, que en ese
momento tenía 4 palabras. Siempre faltaban las palabras 1024 a 1027.

```verilog
// ANTES
if ( rst || (data_cooldown_count == 4'hf) ) begin   // borra la cola tras 15 ciclos
    data_cooldown_count <= 0;
    data_queue_count    <= 0;
    ...

// AHORA: la cola solo se borra con reset
if ( rst ) begin
    data_queue_count    <= 0;
    ...
```

El contador `data_cooldown_count` se eliminó, porque ya no hace falta.

### Cambio 2. Se perdía una palabra al reanudar

**Archivo:** `pcileech_ft601.v:93-103` y `168-171`

Con solo el cambio 1 no bastaba. El FT601 acepta una palabra únicamente cuando
`WR_N = 0` **y** `TXE_N = 0` en el mismo flanco. El código original sacaba la palabra de la
cola sin revisar `WR_N`, así que al reanudar descartaba una que nunca se había enviado.

```verilog
// ANTES
assign FWD = !rst && !FT601_TXE_N && (state == `S_FT601_TX_ACTIVE);

// AHORA: avanza solo si el FT601 de verdad aceptó la palabra
assign FWD = !FT601_TXE_N && wr_activo;
```

- `wr_activo` es una copia interna de `WR_N` (invertida). Se necesita porque el registro
  original está en el pad de salida y no se puede leer desde adentro.
- `wr_siguiente` decide cuándo bajar `WR_N`: solo si habrá una palabra válida que mostrar.
  Reemplaza a `predic`.
- `req_d1` y `req_d2` cuentan las palabras ya pedidas a la FIFO que vienen en camino. Así
  la cola de 5 posiciones nunca se desborda:

```verilog
// ANTES:  ... && (data_queue_count < 4)
// AHORA:
... && ((data_queue_count + req_d1 + req_d2) < 4'd5)
```

### Cambio 3. Si la FIFO se llenaba, los datos se perdían

**Archivos:** `ft601_loopback.v:130-135`, `pcileech_ft601.v:167, 189, 204` y `ft601.v:98, 157, 173`

Nada frenaba la recepción. Ahora la FIFO avisa con la señal `rx_ok`:

```verilog
// En la FIFO
if (fifo_count >= fin - 16)               rx_ok <= 1'b0;  // casi llena: parar
else if (fifo_count <= fin - 16 - 1024)   rx_ok <= 1'b1;  // ya hay espacio: seguir
```

- Para 16 palabras **antes** de llenarse, porque hay datos que ya vienen en camino.
- Reanuda solo cuando caben 1024 palabras, para no estar parando y arrancando.

Con `rx_ok = 0`, `pcileech_ft601.v` deja de leer. El FT601 guarda los datos y la PC espera.

### Cambio 4. El envío podía bloquear la recepción

**Archivo:** `pcileech_ft601.v:96-97, 172-173, 218`

Una vez en modo envío, la FPGA solo salía cuando `TXE_N` subía. Si la PC estaba leyendo y no
había nada que enviar, se quedaba ahí sin atender los datos nuevos.

```verilog
wire tx_ceder = (tx_ocioso >= 3'd4) && !din_wr_en && !FT601_RXF_N && rx_ok;
...
state <= (FT601_TXE_N || tx_ceder) ? `S_FT601_TX_COOLDOWN1 : `S_FT601_TX_ACTIVE;
```

Ahora, tras 4 ciclos sin nada que enviar y con datos por recibir, cede el turno.

### Cambio 5. FIFO en Block RAM y más grande

**Archivo:** `ft601_loopback.v:89-117`

La memoria estaba dentro de un `always` con reset asíncrono. Vivado no puede usar Block RAM
así, de modo que la FIFO se hacía con 65 mil flip-flops y no podía crecer.

```verilog
// AHORA: la memoria va en su propio always, sin reset
always @(posedge clk) begin
    if (write_fire) fifo_mem[wr_ptr] <= din_data;
    if (read_fire)  dout_data <= fifo_mem[rd_ptr];
end
```

`fin` pasó de 2048 a 32768, y el ancho de los punteros ahora se calcula solo con
`$clog2(fin)` en vez de estar fijo en 12.

---

## 2. Python

Solo cambió `test_ft601_stress.py`. `reset_ft601.py`, `test_pdf.py`, `test_ft.py` y
`test_deep.py` están igual que antes.

### Dónde se iba el tiempo (1024 palabras, versión original)

| Parte | Tiempo | % |
|---|---|---|
| Generar datos con `random.randint` | 416 µs | 52% |
| Comparar palabra por palabra | 194 µs | 24% |
| Convertir a bytes | 56 µs | 7% |
| **USB + FPGA** | **134 µs** | **17%** |

### Cambio 1. numpy en vez de ciclos `for`

```python
# ANTES: una palabra a la vez
expected_words = [random.randint(minimum, maximum) for _ in range(WORDS_PER_BATCH)]
raw_write = to_bytes(expected_words)
for i, expected in enumerate(expected_words):
    actual = int.from_bytes(raw_read[offset:offset + 4], "little")
    if actual == expected: ...

# AHORA: todo el bloque de una vez
expected_words = rng.integers(minimum, maximum, WORDS_PER_BATCH,
                              dtype=np.uint32, endpoint=True)
raw_write = expected_words.tobytes()
actual_words = np.frombuffer(raw_read, dtype="<u4", count=n_read)
wrong = np.flatnonzero(actual_words != expected_words[:n_read])
```

Se siguen comprobando **todas** las palabras, igual que antes.

### Cambio 2. Bloques más grandes

`WORDS_PER_BATCH` pasó de 1024 a 32768, y se puede elegir con `--words`.
**Requiere el `.bit` nuevo**: con el anterior falla al pasar de 1024.

| `--words` | Velocidad con verificación |
|---|---|
| 1024 | 26 MB/s |
| 2048 | 49 MB/s |
| 4097 | 72 MB/s |
| 32768 | 135 MB/s |

### Cambio 3. Que no se quede colgado

- **Timeout de 2 s** al leer y escribir (antes era `0`, y si la FPGA no respondía el script
  se quedaba esperando).
- **`read_batch` junta lecturas parciales**: el driver puede devolver menos bytes de los
  pedidos, así que lee hasta completar el bloque.

### Cambio 4. Reporte

- Nueva línea `Velocidad USB+FPGA`, que no cuenta el tiempo de Python.
- Guarda en detalle 50 errores como máximo, para no llenar la pantalla. El total sí se
  cuenta completo.

---

## 3. Archivos nuevos

| Archivo | Para qué sirve |
|---|---|
| `programar_fpga.sh` / `.tcl` | Programa la FPGA por JTAG con Vivado 2025.1, sin interfaz gráfica |
| `compilar_fpga.sh` / `.tcl` | Compila el Verilog y genera `build/ft601.bit` (unos 3 min) |
| `reporte_fpga.sh` / `.tcl` / `.py` | Muestra recursos y frecuencias; los guarda en `REPORTE_FPGA.txt` y `.md` |
| `sim/tb_ft601_grande.v` | Testbench con un modelo del chip FT601 |
| `sim/correr_sim.py` | Genera los datos con numpy, simula con Icarus y compara |
| `build/` | Bitstream nuevo y reportes de Vivado |
| `respaldo_original/` | Archivos originales, sin modificar |

## 4. Cómo se comprobó

| Prueba | Código original | Código corregido |
|---|---|---|
| Simulación (13 escenarios) | 2 de 13 | **39 de 39** (13 × 3 semillas) |
| Tarjeta real, bloque de 1024 | sin errores | sin errores |
| Tarjeta real, más de 1024 | pierde palabras | sin errores hasta 32768 |
| Prueba larga en la tarjeta | no se hizo | **2,621 millones de palabras (10.5 GB), 0 errores** |

## 5. Cómo usarlo

```bash
./programar_fpga.sh                             # programar (se borra al quitar la alimentación)
python3 test_ft601_stress.py --batches 10000    # probar en la tarjeta
python3 sim/correr_sim.py                       # simular
./compilar_fpga.sh                              # recompilar si cambias el Verilog
```

**Si una prueba falla**, quedan datos viejos en el FT601 y las siguientes salen mal. Corre
`./programar_fpga.sh` y luego `python3 reset_ft601.py` (opción 1), en ese orden.

## 6. Pendientes

- **Margen de timing justo:** WNS de 0.381 ns. Cumple, pero hay que revisarlo si agregas lógica.
- **La copia en `~/Documentos/cic/DCC/verilog_usb3/vivado/ft601/` sigue con el bug.** Para
  corregirla, copia ahí los tres `.v` de `ft601/`.
- **No uses los `.bit` viejos** (`ft601.bit` de la raíz y `ft601/ft601.runs/impl_1/ft601.bit`).
  El bueno es `build/ft601.bit`.
- **`progra.sh` y `cp_bit.sh` son los scripts antiguos** y usan esos `.bit` viejos.

---

## Segunda ronda de cambios (Verilog)

Los `.v` de antes están en `respaldo_v2/`.

| Archivo | Cambio |
|---|---|
| `pcileech_ft601.v` | Solo pasa a escribir si hay algo que mandar (`tx_hay`) |
| `pcileech_ft601.v` | Si la máquina de estados cae en un estado inválido, regresa a IDLE |
| `ft601_loopback.v` | Nuevo módulo `bloques`: manda a la PC en bloques de 4 KB. Lo que sobra sale 10 µs después de que la PC deja de mandar |
| `ft601.v` | Conecta lo anterior, y suelta el reset en sincronía con `ft601_clk` |

Probado: 26/26 simulaciones y 655 millones de palabras en la tarjeta, 0 errores. La velocidad quedó
igual (~150 MB/s por sentido), porque el límite está en el programa de la PC y no en la FPGA.
