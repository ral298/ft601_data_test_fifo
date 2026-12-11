# Arquitectura del sistema

Este sistema comunica una PC con una FPGA por **USB 3**. La PC manda datos, la FPGA los guarda en una
memoria y los regresa iguales. Sirve para medir la velocidad de la comunicación y comprobar que no se
pierde ningún dato.

1. [Las partes](#1-las-partes)
2. [El mapa completo](#2-el-mapa-completo)
3. [El viaje de un dato](#3-el-viaje-de-un-dato)
4. [Los pines](#4-los-pines)
5. [El controlador del FT601](#5-el-controlador-del-ft601)
6. [La FIFO](#6-la-fifo)
7. [El módulo `bloques`](#7-el-módulo-bloques)
8. [Los relojes y el reset](#8-los-relojes-y-el-reset)
9. [El programa de la PC](#9-el-programa-de-la-pc)
10. [Recursos y velocidad](#10-recursos-y-velocidad)
11. [Texto para el reporte](#11-texto-para-el-reporte)

## 1. Las partes

```
 ┌──────┐   USB 3    ┌─────────┐  bus de 32 bits  ┌──────────────┐
 │  PC  │◄──────────►│  FT601  │◄────────────────►│ FPGA Artix-7 │
 └──────┘  5 Gbit/s  └─────────┘     100 MHz      └──────────────┘
```

| Parte | Qué es | Qué hace |
|---|---|---|
| **PC** | Un programa en Python y C | Manda los datos, los recibe y los revisa |
| **FT601** | Un chip de FTDI | Convierte el USB 3 en un bus de 32 bits que la FPGA entiende |
| **FPGA** | Artix-7 75T (`xc7a75tfgg484-2`) | Guarda los datos y los regresa |

Cada dato es una **palabra de 32 bits**, o sea 4 bytes.

## 2. El mapa completo

```
                                FPGA Artix-7 75T
         ┌──────────────────────────────────────────────────────────────────┐
         │                                                                  │
         │  ┌───────────────────┐    dout, dout_valid     ┌──────────────┐  │
 PC      │  │                   ├────────────────────────►│              │  │
 ▲│      │  │   CONTROLADOR     │         rx_ok           │     FIFO     │  │
 ││ USB 3│  │  pcileech_ft601   │◄────────────────────────┤    32,768    │  │
 │▼      │  │                   │   core_din_n (datos)    │   palabras   │  │
┌─────┐  │  │  decide si lee    │◄──────[registro]────────┤              │  │
│FT601│◄─┼─►│  o escribe        │                         │ ft601_       │  │
└─────┘  │  │                   │        tx_hay           │  loopback    │  │
 bus de  │  │                   │◄──────────────┐         │              │  │
 32 bits │  │                   │           ┌───┴─────┐   │              │  │
         │  │                   ├──────────►│ BLOQUES ├──►│              │  │
         │  └───────────────────┘   pide    └─────────┘   └──────────────┘  │
         │                       (din_req_data)    saca una palabra         │
         └──────────────────────────────────────────────────────────────────┘
```

| Módulo | Archivo | Qué hace |
|---|---|---|
| `ft601` | `ft601.v` | El módulo principal: une a los demás y hace el reset |
| `pcileech_ft601` | `pcileech_ft601.v` | **El controlador:** habla con el chip FT601 |
| `ft601_loopback` | `ft601_loopback.v` | **La FIFO:** guarda lo que llega y lo regresa en el mismo orden |
| `bloques` | `ft601_loopback.v` | Agrupa los datos que van a la PC en bloques de 4 KB |

El mismo mapa, dibujado por Vivado:

![RTL de los módulos](rtl_1_modulos.png)

## 3. El viaje de un dato

| Paso | Dónde | Qué pasa |
|:-:|---|---|
| 1 | PC | El programa manda la palabra por USB |
| 2 | FT601 | La recibe y baja `RXF_N`: "tengo datos para ti" |
| 3 | Controlador | La lee del bus (`dout`) y avisa con `dout_valid` |
| 4 | FIFO | La guarda |
| 5 | `bloques` | Cuando ya hay 1,024 palabras, sube `tx_hay`: "hay algo que mandar" |
| 6 | Controlador | La pide, y **2 ciclos después** le llega |
| 7 | Controlador | La pone en el bus y baja `WR_N`: "toma una palabra" |
| 8 | FT601 | La manda por USB |
| 9 | PC | La recibe y revisa que sea igual a la que mandó |

## 4. Los pines

### Cómo leer los nombres

Hay dos cosas que confunden. Con estas dos reglas se entiende todo:

**1. La `_N` al final significa "al revés".** `0` quiere decir **sí** y `1` quiere decir **no**.

> Por ejemplo, `RXF_N = 0` es "sí hay datos" y `RXF_N = 1` es "no hay datos".

**2. RX y TX se ven desde el lado de la FPGA:**

```
 RX = recibir  :  PC ───► FPGA
 TX = mandar   :  PC ◄─── FPGA
```

### Los pines del FT601

Son 44 cables entre el FT601 y la FPGA:

```
      FT601                                             FPGA
   ┌─────────┐                                       ┌─────────┐
   │         │◄════════ DATA (32) ══════════════════►│         │   los datos
   │         │◄════════ BE (4) ═════════════════════►│         │   qué bytes valen
   │         │                                       │         │
   │         │───────── CLK ────────────────────────►│         │   el reloj
   │         │───────── RXF_N ──────────────────────►│         │   "tengo datos para ti"
   │         │───────── TXE_N ──────────────────────►│         │   "tengo espacio"
   │         │                                       │         │
   │         │◄──────── OE_N ────────────────────────│         │   "usa tú los cables"
   │         │◄──────── RD_N ────────────────────────│         │   "dame una palabra"
   │         │◄──────── WR_N ────────────────────────│         │   "toma una palabra"
   │         │◄──────── SIWU_N ──────────────────────│         │   (no se usa)
   │         │◄──────── RESET_N ─────────────────────│         │   "reiníciate"
   └─────────┘                                       └─────────┘
```

| Pin | Cables | Quién lo maneja | Qué significa en `0` | Qué significa en `1` |
|---|:-:|---|---|---|
| `DATA` | 32 | El que esté hablando | Son los datos: una palabra | |
| `BE` | 4 | El que esté hablando | Ese byte no vale | Ese byte sí vale |
| `CLK` | 1 | FT601 | Es el reloj de 100 MHz: un ciclo cada 10 ns | |
| `RXF_N` | 1 | FT601 | **Hay datos** de la PC para leer | No hay nada que leer |
| `TXE_N` | 1 | FT601 | **Hay espacio**, se le puede mandar | Está lleno, hay que esperar |
| `OE_N` | 1 | FPGA | El **FT601** usa los cables de datos | La **FPGA** usa los cables de datos |
| `RD_N` | 1 | FPGA | **Dame** una palabra | No me des |
| `WR_N` | 1 | FPGA | **Toma** una palabra | No te estoy dando |
| `SIWU_N` | 1 | FPGA | No se usa | Siempre está en 1 |
| `RESET_N` | 1 | FPGA | El FT601 se reinicia | Trabaja normal |

En el Verilog se llaman igual, con `ft601_` al principio (`ft601_rxf_n`, `ft601_clk`...). La única
diferencia es `RESET_N`, que se llama `ft601_rst_n`.

`BE` tiene un cable por cada byte de la palabra. Al mandar, la FPGA siempre pone `1111`, porque
siempre manda los 4 bytes. Al recibir no lo revisa.

### Las dos reglas

En cada ciclo de reloj pasa una palabra **solo si se cumple todo** lo de una de estas reglas:

| Para | El FT601 dice | La FPGA dice |
|---|---|---|
| **Recibir** (PC → FPGA) | `RXF_N = 0`: tengo datos | `OE_N = 0` y `RD_N = 0`: usa los cables y dame |
| **Mandar** (FPGA → PC) | `TXE_N = 0`: tengo espacio | `WR_N = 0`: toma |

Si falta una sola, **en ese ciclo no pasó ninguna palabra**.

### ¿Quieres verlo ciclo por ciclo?

➡️ **[El FT601 explicado](FT601_EXPLICADO.md)**

| Para ver... | Ir a |
|---|---|
| Qué pasa en cada ciclo cuando la FPGA **recibe** | [Sección 4](FT601_EXPLICADO.md#4-la-fpga-recibe) |
| Qué pasa en cada ciclo cuando la FPGA **manda** | [Sección 5](FT601_EXPLICADO.md#5-la-fpga-manda) |
| En qué pin físico está cada cable | [Sección 8](FT601_EXPLICADO.md#8-dónde-está-conectado-cada-pin) |
| Qué significa cada palabra rara | [Diccionario](FT601_EXPLICADO.md#10-diccionario) |

### Los demás pines de la FPGA

| Pin | Dirección | Para qué sirve |
|---|---|---|
| `clk` | Entra | Reloj de 100 MHz de la tarjeta |
| `user_sw2_n` | Entra | Botón de reset |
| `user_sw1_n` | Entra | No se usa |
| `user_ld1_n` | Sale | LED que parpadea: la FPGA está funcionando |
| `user_ld2_n` | Sale | LED que cambia cada vez que llegan datos de la PC |

### Los pines de los módulos

Los pines de arriba salen de la FPGA. **Adentro**, cada módulo tiene además sus propios pines, que lo unen
con los demás:

| Módulo | Sus pines están en |
|---|---|
| El controlador (`pcileech_ft601`) | [Sección 5](#los-pines-del-controlador) |
| La FIFO (`ft601_loopback`) | [Sección 6](#los-pines-de-la-fifo) |
| `bloques` | [Sección 7](#los-pines-de-bloques) |
| El principal (`ft601`) | Son los de esta sección |

En los pines de adentro **no** aplica lo de "al revés": `1` es sí y `0` es no.

### Cómo se unen

```
   CONTROLADOR                                        FIFO
 ┌──────────────┐                               ┌───────────────┐
 │         dout ├──────────────────────────────►│ din_data      │   recibir:
 │   dout_valid ├────────┬─────────────────────►│ din_valid     │   PC ──► FPGA
 │        rx_ok │◄───────│──────────────────────┤ rx_ok         │
 │              │        │                      │               │
 │          din │◄───────│─────[registro]───────┤ dout_data     │   mandar:
 │    din_wr_en │◄───────│─────[registro]───────┤ dout_valid    │   FPGA ──► PC
 │              │        │                      │               │
 │              │        │      BLOQUES         │               │
 │              │        │    ┌─────────┐       │               │
 │              │        └───►│ entra   │       │               │
 │ din_req_data ├────────────►│ pide    │       │               │
 │              │             │    saca ├──────►│ dout_req_data │
 │       tx_hay │◄────────────┤ hay     │       │               │
 └──────────────┘             └─────────┘       └───────────────┘
```

Lo confuso es que el controlador y la FIFO usan los nombres `din` y `dout`, y **cada uno lo ve desde su
lado**: `din` es lo que le entra y `dout` es lo que le sale. Por eso el `dout` de uno va al `din` del otro.

Estos son los nombres de los cables en `ft601.v`:

| Cable | Sale de | Entra a | Qué lleva |
|---|---|---|---|
| `com_rx_data32` | Controlador, `dout` | FIFO, `din_data` | La palabra que llegó de la PC |
| `com_rx_valid32` | Controlador, `dout_valid` | FIFO, `din_valid`, y `bloques`, `entra` | "Llegó una palabra" |
| `fifo_rx_ok` | FIFO, `rx_ok` | Controlador, `rx_ok` | "Hay espacio, sigue recibiendo" |
| `core_din_ready` | Controlador, `din_req_data` | `bloques`, `pide` | "Pásame una palabra" |
| `tx_saca` | `bloques`, `saca` | FIFO, `dout_req_data` | "Saca una palabra" |
| `core_din` → `core_din_n` | FIFO, `dout_data` | Controlador, `din` | La palabra que va a la PC |
| `core_din_wr_en` → `core_din_wr_en_n` | FIFO, `dout_valid` | Controlador, `din_wr_en` | "Ahí va una palabra" |
| `tx_hay` | `bloques`, `hay` | Controlador, `tx_hay` | "Hay algo que mandar" |

Los dos que tienen flecha (→) pasan por un registro, y por eso llegan un ciclo después.

## 5. El controlador del FT601

Archivo: `pcileech_ft601.v`. Está basado en el proyecto **PCILeech**, de Ulf Frisk.
Más detalle en [El FT601 explicado](FT601_EXPLICADO.md).

### Los pines del controlador

```
                   ┌─────────────────────┐
              clk ►│                     │
              rst ►│                     │
                   │                     │
   ┌ FT601_DATA ◄─►│                     │► dout          ┐ lo que llegó
   │ FT601_BE    ◄─│                     │► dout_valid    ┘ de la PC
 F │ FT601_RXF_N  ►│     CONTROLADOR     │
 T │ FT601_TXE_N  ►│    pcileech_ft601   │◄ din           ┐ lo que va
 6 │ FT601_OE_N  ◄─│                     │◄ din_wr_en     │ a la PC
 0 │ FT601_RD_N  ◄─│                     │► din_req_data  ┘
 1 │ FT601_WR_N  ◄─│                     │
   └ FT601_SIWU_N◄─│                     │◄ rx_ok         ┐ permisos
                   │                     │◄ tx_hay        ┘
                   └─────────────────────┘
```

| Pin | Bits | Dirección | Qué hace |
|---|:-:|---|---|
| `clk` | 1 | Entra | El reloj del FT601 (`ft601_clk`) |
| `rst` | 1 | Entra | `1` = reiniciar |
| `FT601_...` | 42 | Entra y sale | Los pines del chip FT601, explicados en la [sección 4](#los-pines-del-ft601) |
| `dout` | 32 | Sale | La palabra que llegó de la PC |
| `dout_valid` | 1 | Sale | `1` = en `dout` hay una palabra, guárdala |
| `din` | 32 | Entra | La palabra que va a la PC |
| `din_wr_en` | 1 | Entra | `1` = en `din` hay una palabra, mándala |
| `din_req_data` | 1 | Sale | `1` = pásame otra palabra |
| `rx_ok` | 1 | Entra | `1` = la FIFO tiene espacio, puedes recibir |
| `tx_hay` | 1 | Entra | `1` = hay algo que mandar a la PC |

El reloj y el reset del FT601 (`CLK` y `RESET_N`) no pasan por el controlador: los maneja `ft601.v`.

### El problema: un solo bus

Entre el FT601 y la FPGA hay **un solo juego de 32 cables de datos**. O se lee o se escribe, **nunca las
dos cosas a la vez**. El trabajo del controlador es tomar turnos.

Para eso usa los pines y las dos reglas de la [sección 4](#4-los-pines).

### La máquina de estados

Decide de quién es el turno. Tiene 12 estados:

```
                            ┌──────────┐
        ┌──────────────────►│   IDLE   │◄──────────────────┐
        │                   └──┬────┬──┘                   │
        │   la PC mandó algo   │    │   hay algo que mandar│
        │   y cabe en la FIFO  │    │   y cabe en el FT601 │
        │   (tiene prioridad)  ▼    ▼                      │
        │         RX_WAIT 1, 2, 3  TX_WAIT 1, 2            │
        │                      │    │                      │
        │                      ▼    ▼                      │
        │             RX_ACTIVE      TX_ACTIVE             │
        │             recibe 1       manda 1               │
        │             palabra por    palabra por           │
        │             ciclo          ciclo                 │
        │                      │    │                      │
        │  ya no hay datos, o  │    │  el FT601 se llenó, o│
        │  la FIFO casi llena  ▼    ▼  toca recibir        │
        └────────── RX_COOLDOWN     TX_COOLDOWN ───────────┘
                       1, 2            1, 2
```

| Estado | Qué hace |
|---|---|
| `IDLE` | Espera. Si hay datos de la PC, los recibe primero |
| `RX_WAIT` y `TX_WAIT` | Prepara el bus para recibir o mandar |
| `RX_ACTIVE` | **Recibe** una palabra por ciclo |
| `TX_ACTIVE` | **Manda** una palabra por ciclo |
| `RX_COOLDOWN` y `TX_COOLDOWN` | Deja libre el bus antes de cambiar de turno |

Deja de mandar (`TX_ACTIVE`) en dos casos:
- el FT601 se llenó (`TXE_N = 1`), o
- pasaron 4 ciclos sin nada que mandar y la PC tiene datos para la FPGA.

Si por un error llega a un estado que no existe, regresa a `IDLE`.

### La cola de salida

Desde que el controlador pide una palabra hasta que le llega pasan **2 ciclos**. Si el FT601 se llena de
repente, ya hay palabras en camino. Para no perderlas hay una **cola de 5 palabras**:

```
 FIFO ──► [ 4 ][ 3 ][ 2 ][ 1 ][ 0 ] ──► FT601
                                └► la siguiente en salir
```

- **Avanza** solo cuando el FT601 de verdad aceptó la palabra, o sea, cuando se cumple la regla de escribir:

  ```verilog
  assign FWD = !FT601_TXE_N && wr_activo;     // wr_activo = 1 cuando WR_N = 0
  ```

- **No se desborda**, porque al pedir más también se cuentan las que vienen en camino (`req_d1` y `req_d2`):

  ```verilog
  (data_queue_count + req_d1 + req_d2) < 5
  ```

### Las señales de adentro

| Señal | Qué es |
|---|---|
| `state` | En qué estado está |
| `OE` | `1` = la FPGA usa los cables de datos. `0` = los usa el FT601 |
| `FT601_DATA_OUT` | La cola de salida, de 5 palabras |
| `data_queue_count` | Cuántas palabras hay en la cola |
| `wr_activo` | `1` cuando `WR_N = 0`, o sea, cuando se está ofreciendo una palabra |
| `FWD` | `1` = el FT601 aceptó la palabra, la cola avanza |
| `req_d1` y `req_d2` | Las palabras que ya se pidieron y vienen en camino |
| `tx_ocioso` | Cuántos ciclos lleva sin nada que mandar |
| `tx_ceder` | `1` = le da el turno a la PC |

### El orden de los bytes

El controlador entrega los 4 bytes **en orden inverso**: si la PC manda `0x11223344`, dentro de la FPGA se
ve `0x44332211`. Al regresar se invierten otra vez, así que la PC recibe lo mismo que mandó.

## 6. La FIFO

Archivo: `ft601_loopback.v`, módulo `ft601_loopback`

FIFO significa *el primero que entra es el primero que sale* (*First In, First Out*). Es como una fila:
los datos salen en el mismo orden en que llegaron.

| Dato | Valor |
|---|---:|
| Capacidad | 32,768 palabras de 32 bits (128 KB) |
| Memoria | 32 bloques de Block RAM |
| Velocidad | Puede guardar una palabra y sacar otra en el mismo ciclo |

### Los pines de la FIFO

```
                   ┌─────────────────────┐
              clk ►│                     │
            reset ►│                     │
                   │        FIFO         │
 entra ┌ din_data ►│   ft601_loopback    │► dout_data      ┐
       └ din_valid►│                     │► dout_valid     │ sale
                   │                     │◄ dout_req_data  ┘
            rx_ok ◄│                     │
                   └─────────────────────┘
```

| Pin | Bits | Dirección | Qué hace |
|---|:-:|---|---|
| `clk` | 1 | Entra | El reloj del FT601 (`ft601_clk`) |
| `reset` | 1 | Entra | `1` = vaciar la FIFO |
| `din_data` | 32 | Entra | La palabra que se va a guardar |
| `din_valid` | 1 | Entra | `1` = en `din_data` hay una palabra, guárdala |
| `dout_req_data` | 1 | Entra | `1` = saca una palabra |
| `dout_data` | 32 | Sale | La palabra que salió |
| `dout_valid` | 1 | Sale | `1` = en `dout_data` hay una palabra. Sube **un ciclo después** de pedirla |
| `rx_ok` | 1 | Sale | `1` = hay espacio. `0` = casi llena, ya no mandes |

Tiene un parámetro: `fin`, que es cuántas palabras caben (32,768).

### Por dentro

Es una memoria circular con dos flechas: `wr_ptr` dice dónde guardar y `rd_ptr` de dónde sacar.

```
        rd_ptr                      wr_ptr
          ▼                           ▼
 ┌────┬────┬────┬────┬────┬────┬────┬────┬────┐
 │    │ D1 │ D2 │ D3 │ D4 │ D5 │ D6 │    │    │   al llegar al final, regresan al principio
 └────┴────┴────┴────┴────┴────┴────┴────┴────┘
          └► de aquí sale             └► aquí entra la siguiente
```

```verilog
always @(posedge clk) begin
    if (write_fire) fifo_mem[wr_ptr] <= din_data;     // guardar
    if (read_fire)  dout_data <= fifo_mem[rd_ptr];    // sacar
end
```

| Señal de adentro | Qué es |
|---|---|
| `fifo_mem` | La memoria, hecha con Block RAM |
| `wr_ptr` | Dónde se guarda la siguiente palabra |
| `rd_ptr` | De dónde sale la siguiente palabra |
| `fifo_count` | Cuántas palabras hay guardadas |
| `write_fire` | `1` = en este ciclo se guarda una (llegó una y hay espacio) |
| `read_fire` | `1` = en este ciclo se saca una (la pidieron y hay) |

### El freno (`rx_ok`)

Para que nunca se llene y se pierdan datos, la FIFO le avisa al controlador si puede seguir recibiendo:

```
 palabras en la FIFO

 32,768 ┤ llena
 32,752 ┤─────── rx_ok = 0 : deja de recibir
        │
 31,728 ┤─────── rx_ok = 1 : sigue recibiendo
        │
      0 ┤ vacía
```

- Se detiene **16 palabras antes** de llenarse, porque hay datos que ya vienen en camino.
- Sigue cuando se liberan **1,024 palabras más**, para no estar parando y arrancando a cada rato.

Mientras está detenida **no se pierde nada**: los datos se quedan en el FT601 y la PC espera.

Por eso se pueden mandar 16 MB por una FIFO de 128 KB: los datos **solo van de paso**.

## 7. El módulo `bloques`

Archivo: `ft601_loopback.v`, módulo `bloques`

El FT601 junta los datos en paquetes de 4 KB (1,024 palabras). Si la FPGA **se detiene a la mitad de un
paquete**, el chip cree que ya acabó, manda el paquete incompleto y le corta la lectura a la PC.

Para evitarlo, `bloques` cuenta cuántas palabras hay en la FIFO y decide cuándo pueden salir:

| Caso | Qué hace |
|---|---|
| Hay 1,024 o más | Deja salir **un bloque completo** |
| Hay menos de 1,024 y la PC sigue mandando | Espera a que se junten |
| Hay menos de 1,024 y la PC lleva 1,024 ciclos (10 µs) sin mandar | Deja salir **lo que sobra** |

### Los pines de `bloques`

```
                   ┌─────────────────────┐
              clk ►│                     │
            reset ►│       BLOQUES       │
                   │                     │
            entra ►│                     │► saca
             pide ►│                     │► hay
                   └─────────────────────┘
```

| Pin | Bits | Dirección | Qué hace |
|---|:-:|---|---|
| `clk` | 1 | Entra | El reloj del FT601 (`ft601_clk`) |
| `reset` | 1 | Entra | `1` = empezar de cero |
| `entra` | 1 | Entra | `1` = entró una palabra a la FIFO. Sirve para contarlas |
| `pide` | 1 | Entra | `1` = el controlador pide una palabra |
| `saca` | 1 | Sale | `1` = le dice a la FIFO que saque una |
| `hay` | 1 | Sale | `1` = le avisa al controlador que hay algo listo para mandar |

Por aquí **no pasan los datos**, solo los permisos: `bloques` deja pasar el `pide` hacia la FIFO únicamente
cuando ya se puede mandar:

```verilog
assign hay  = (pend != 0) && (faltan != 0 || vaciando);
assign saca = pide && hay;
```

Tiene un parámetro: `ESPERA`, que es cuántos ciclos espera antes de mandar lo que sobra (1,024).

| Señal de adentro | Qué es |
|---|---|
| `pend` | Cuántas palabras hay en la FIFO |
| `faltan` | Cuántas faltan por mandar del bloque actual |
| `quieto` | Cuántos ciclos lleva la PC sin mandar nada |
| `vaciando` | `1` = está mandando lo que sobra |

## 8. Los relojes y el reset

Archivo: `ft601.v`, el módulo principal. Sus pines son los de la [sección 4](#4-los-pines).

| Reloj | De dónde viene | Qué mueve |
|---|---|---|
| `ft601_clk`, 100 MHz | Del chip FT601 | El controlador, la FIFO y `bloques` |
| `clk`, 100 MHz | De la tarjeta | El reset y un LED |

No se usan PLL.

Al encender, o al presionar el botón `sw2`, hay un **reset de 64 ciclos** que también reinicia al FT601.
Se suelta en sincronía con `ft601_clk` (`rst_ft`), para que todos los módulos arranquen al mismo tiempo.

## 9. El programa de la PC

```
 test_ft601_stress_c.py     genera los números y los compara     (Python)
          │
   lib/ft601_c.py           une a Python con C                   (Python)
          │
   lib/libft601.so          manda y recibe por USB               (C)
          │
        libusb              acceso al USB                        (Linux)
```

Es rápido por tres razones:

1. **Manda y recibe al mismo tiempo**, con dos hilos. También es necesario: si mandara todo sin leer, la
   FIFO se llenaría y todo se detendría.
2. **Siempre tiene hasta 6 transferencias listas en cada sentido.** En cuanto acaba una, el USB sigue con
   la otra sin esperar al programa:

   ```
   listas:  [64 KB][64 KB][64 KB][64 KB][64 KB][64 KB] ──► USB, sin pausas
   ```

3. **Genera y compara los números todos juntos**, con numpy.

## 10. Recursos y velocidad

| Recurso | Usado | Disponible | % |
|---|---:|---:|---:|
| LUT | 2,226 | 47,200 | 4.7 % |
| Flip-flops | 3,632 | 94,400 | 3.8 % |
| Block RAM | 40 | 105 | 38.1 % |
| DSP | 0 | 180 | 0 % |

De los 40 Block RAM, la FIFO usa 32. Los otros 8 son del ILA, la herramienta de depuración de Vivado.

| Velocidad | Valor |
|---|---:|
| Máximo teórico del bus (32 bits × 100 MHz) | 400 MB/s |
| Máximo teórico por sentido, porque el bus se reparte entre ida y vuelta | 200 MB/s |
| **Medida, por sentido** (mandando 16 MB) | **180.9 MB/s** |

El detalle está en [`recursos.md`](recursos.md) y [`velocidad.md`](velocidad.md).

## 11. Texto para el reporte

> El sistema comunica una PC con una FPGA Artix-7 75T mediante el circuito FT601 de FTDI, que actúa como
> puente entre el puerto USB 3 y un bus paralelo bidireccional de 32 bits a 100 MHz. La arquitectura
> implementada en la FPGA consta de tres módulos principales: un controlador para el FT601, una memoria
> FIFO y un módulo de control de bloques.
>
> El controlador, basado en el proyecto PCILeech de Ulf Frisk, opera el FT601 en modo FIFO síncrono 245.
> Debido a que el bus es compartido, una máquina de 12 estados alterna entre la recepción y la
> transmisión, dando prioridad a la primera. Una cola de salida de cinco palabras compensa la latencia de
> lectura de la FIFO y evita la pérdida de datos cuando el FT601 detiene la transmisión.
>
> Los datos recibidos se almacenan en una FIFO circular de 32,768 palabras de 32 bits (128 KiB),
> implementada en 32 bloques de Block RAM. Para evitar su desbordamiento se incorporó un control de flujo
> con histéresis: la recepción se detiene cuando restan 16 posiciones libres y se reanuda cuando se han
> liberado 1,024 posiciones más. Finalmente, el módulo de control de bloques agrupa la transmisión hacia
> la PC en bloques de 4 KiB, con el fin de evitar el envío de paquetes incompletos.
>
> En la PC, un controlador desarrollado en lenguaje C sobre la biblioteca libusb envía y recibe los datos
> de forma simultánea.
