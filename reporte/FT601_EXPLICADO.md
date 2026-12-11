# El FT601 explicado

Cómo hablan el chip FT601 y la FPGA: qué hace cada pin y qué pasa en cada ciclo de reloj. Para ver el
sistema completo: [**ARQUITECTURA.md**](ARQUITECTURA.md).

Las tablas ciclo por ciclo se comprobaron simulando este mismo diseño.

1. [La idea en una frase](#1-la-idea-en-una-frase)
2. [Los pines](#2-los-pines)
3. [Las dos reglas](#3-las-dos-reglas)
4. [La FPGA recibe](#4-la-fpga-recibe)
5. [La FPGA manda](#5-la-fpga-manda)
6. [Los estados del controlador](#6-los-estados-del-controlador)
7. [El orden de los bytes](#7-el-orden-de-los-bytes)
8. [Dónde está conectado cada pin](#8-dónde-está-conectado-cada-pin)
9. [El lado de la PC](#9-el-lado-de-la-pc)
10. [Diccionario](#10-diccionario)
11. [Fuentes](#11-fuentes)

## 1. La idea en una frase

El FT601 es **un buzón entre la PC y la FPGA**. Tiene dos bandejas de 4 KB:

```
              ┌──────────── FT601 ────────────┐
   PC  ─USB─► │  bandeja RX (PC → FPGA) 4 KB  │ ─► FPGA recibe
   PC  ◄─USB─ │  bandeja TX (FPGA → PC) 4 KB  │ ◄─ FPGA manda
              └───────────────────────────────┘
                     un solo bus de 32 bits
```

- **La FPGA decide** cuándo recibir y cuándo mandar.
- **El FT601 pone el reloj:** 100 MHz, un ciclo cada 10 ns.
- **El bus es uno solo:** en cada momento se recibe *o* se manda, nunca las dos cosas.
- 32 bits × 100 MHz = **400 MB/s** como máximo, repartidos entre ida y vuelta.

Cada bandeja es doble: mientras una mitad viaja por USB, la otra se puede ir usando.

## 2. Los pines

La `_N` al final significa **"al revés"**: `0` = sí, `1` = no. Es lo que más confunde.

| Pin | Cables | Lo maneja | Cuando vale `0` significa |
|---|:-:|---|---|
| `DATA` | 32 | El que hable | Son los datos |
| `BE` | 4 | El que hable | Ese byte no vale (con `1` sí vale) |
| `CLK` | 1 | FT601 | Es el reloj (`ft601_clk`) |
| `RXF_N` | 1 | FT601 | "**Tengo datos para ti**, puedes leer" |
| `TXE_N` | 1 | FT601 | "**Tengo espacio**, puedes mandar" |
| `OE_N` | 1 | FPGA | "FT601, **usa tú los cables** (voy a leer)" |
| `RD_N` | 1 | FPGA | "**Dame** una palabra" |
| `WR_N` | 1 | FPGA | "**Toma** una palabra" |
| `RESET_N` | 1 | FPGA | "Reiníciate" |
| `SIWU_N` | 1 | FPGA | No se usa: siempre está en `1` |

**Los nombres engañan.** El fabricante los llama *Transmit FIFO Empty* y *Receive FIFO Full*, pero es más
fácil leerlos así:

- `RXF_N` → **¿hay algo que recibir?**
- `TXE_N` → **¿puedo mandar?**

RX es lo que **viene de la PC** y TX es lo que **va a la PC**.

## 3. Las dos reglas

En cada ciclo de reloj pasa una palabra **solo si** se cumple una de estas:

> **RECIBIR:** `OE_N = 0` **y** `RD_N = 0` **y** `RXF_N = 0`
>
> **MANDAR:** `WR_N = 0` **y** `TXE_N = 0`

Si falta **una sola** condición, en ese ciclo no pasó nada. Casi todos los errores vienen de creer que una
palabra pasó cuando no pasó.

## 4. La FPGA recibe

En este ejemplo, la PC manda 2 palabras (P1 y P2):

```
 ciclo   1    2    3    4    5    6    7    8
 RXF_N   ______________________________/‾‾‾‾‾‾‾‾‾
 OE_N    ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\___________________/‾‾‾‾
 RD_N    ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\______________/‾‾‾‾
 DATA                   | P1 | P1 | P2
                              ▲    ▲
                             pasa pasa
```

| Ciclo | Estado | `RXF_N` | `OE_N` | `RD_N` | Bus | Qué pasa |
|:-:|---|:-:|:-:|:-:|:-:|---|
| 1 | `IDLE` | **0** | 1 | 1 | – | El FT601 avisa que tiene datos |
| 2 | `RX_WAIT1` | 0 | 1 | 1 | – | La FPGA se prepara |
| 3 | `RX_WAIT2` | 0 | 1 | 1 | – | La FPGA se prepara |
| 4 | `RX_WAIT3` | 0 | **0** | 1 | P1 | El FT601 ya muestra P1, pero **aún no cuenta** |
| 5 | `RX_ACTIVE` | 0 | 0 | **0** | P1 | Se cumple la regla: **pasa P1** |
| 6 | `RX_ACTIVE` | 0 | 0 | 0 | P2 | **Pasa P2** |
| 7 | `RX_ACTIVE` | **1** | 0 | 0 | – | Ya no hay datos: **no pasa nada** |
| 8 | `RX_COOLDOWN1` | 1 | 1 | 1 | – | La FPGA vuelve a tomar los cables |

**¿Por qué `OE_N` baja antes que `RD_N`?** Porque los cables son compartidos. Primero la FPGA los suelta y
el FT601 los toma (`OE_N`); solo entonces se piden datos (`RD_N`). Si los dos los usaran a la vez, habría
un choque eléctrico.

## 5. La FPGA manda

En este ejemplo, el FT601 se llena después de 2 palabras:

```
 ciclo   1    2    3    4    5    6    7    8    9
 TXE_N   ___________________________________/‾‾‾‾‾‾‾‾‾
 WR_N    ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\______________/‾‾‾‾
 DATA                             | P1 | P2 | P3 | P3
                                   ▲    ▲    ✗
                                  pasa pasa no pasa
```

| Ciclo | Estado | `TXE_N` | `WR_N` | Bus | Qué pasa |
|:-:|---|:-:|:-:|:-:|---|
| 1 | `IDLE` | **0** | 1 | – | Hay espacio en el FT601 y hay algo que mandar |
| 2 | `TX_WAIT1` | 0 | 1 | – | La FPGA se prepara |
| 3 | `TX_WAIT2` | 0 | 1 | – | Le pide P1 a la FIFO |
| 4 | `TX_ACTIVE` | 0 | 1 | – | P1 viene en camino |
| 5 | `TX_ACTIVE` | 0 | 1 | – | P1 llega al controlador |
| 6 | `TX_ACTIVE` | 0 | **0** | P1 | Se cumple la regla: **pasa P1** |
| 7 | `TX_ACTIVE` | 0 | 0 | P2 | **Pasa P2** |
| 8 | `TX_ACTIVE` | **1** | 0 | P3 | El FT601 se llenó: **P3 no pasa** |
| 9 | `TX_COOLDOWN1` | 1 | 1 | P3 | La FPGA se detiene |

### ¿Y qué pasa con P3?

No se pierde. Cuando el FT601 se llena, P3 ya estaba puesta y otras 3 venían en camino. Se guardan en una
**cola**, y salen primero cuando vuelve a haber espacio:

| Momento | `TXE_N` | `WR_N` | En la cola |
|---|:-:|:-:|---|
| El FT601 se llena | 1 | 0 | P3 |
| 1 ciclo después | 1 | 1 | P3, P4 |
| 2 ciclos después | 1 | 1 | P3, P4, P5 |
| 3 ciclos después | 1 | 1 | **P3, P4, P5, P6** |
| ... espera lo que haga falta ... | 1 | 1 | P3, P4, P5, P6 |
| Vuelve a haber espacio | 0 | 1 | P3, P4, P5, P6 |
| 4 ciclos después | 0 | **0** | **Pasa P3**, y siguen las demás |

La cola solo avanza cuando el FT601 de verdad aceptó la palabra:

```verilog
assign FWD = !FT601_TXE_N && wr_activo;   // la regla de MANDAR.  wr_activo = 1 cuando WR_N = 0
```

## 6. Los estados del controlador

Están en `pcileech_ft601.v`. El número es el valor de la señal `state`:

| `state` | Nombre | Qué hace | Sale cuando |
|:-:|---|---|---|
| `0` | `IDLE` | Decide. **Recibir tiene prioridad** | `RXF_N = 0` y cabe en la FIFO → recibir. Si no, `TXE_N = 0` y hay algo que mandar → mandar |
| `2` `3` `4` | `RX_WAIT1` a `3` | Cambia el sentido del bus | Solo, si sigue habiendo datos |
| `5` | `RX_ACTIVE` | **Recibe** 1 palabra por ciclo | `RXF_N = 1` (se acabó) o la FIFO está casi llena |
| `6` `7` | `RX_COOLDOWN1` y `2` | Recupera el bus | Solo |
| `8` `9` | `TX_WAIT1` y `2` | Se prepara | Solo, si sigue habiendo espacio |
| `a` | `TX_ACTIVE` | **Manda** 1 palabra por ciclo | `TXE_N = 1` (lleno), o no hay nada que mandar y la PC quiere hablar |
| `b` `c` | `TX_COOLDOWN1` y `2` | Termina | Solo |

## 7. El orden de los bytes

El USB manda bytes sueltos. El FT601 los junta de 4 en 4, **el primero en la parte baja**, y el controlador
los **invierte**:

```
 Python, dtype "<u4"        0x 11 22 33 44     el número
                            44  33  22  11     así viajan los bytes por USB
 Bus FT601 (DATA)           0x 11 22 33 44     el primero queda abajo
 Dentro de la FPGA (dout)   0x 44 33 22 11     el controlador los invierte
 Bus FT601 (DATA)           0x 11 22 33 44     al mandar, los invierte otra vez
 Python                     0x 11 22 33 44     llega igual que como salió
```

Aquí no importa, porque se invierten dos veces. Pero si la FPGA **hace cuentas** con los datos, primero hay
que regresarlos a su orden.

## 8. Dónde está conectado cada pin

Son los pines físicos del chip FPGA, según el archivo `.xdc`. Todos son de 3.3 V (LVCMOS33).

| Señal | Pin | | Señal | Pin |
|---|---|---|---|---|
| `ft601_clk` | K18 | | `ft601_rst_n` | N13 |
| `ft601_rxf_n` | AA18 | | `clk` | J19 |
| `ft601_txe_n` | AA19 | | `user_sw1_n` | F19 |
| `ft601_oe_n` | W17 | | `user_sw2_n` | F20 |
| `ft601_rd_n` | P16 | | `user_ld1_n` | G21 |
| `ft601_wr_n` | W19 | | `user_ld2_n` | G22 |
| `ft601_siwu_n` | AB18 | |  |  |

| Bits | Pines, del menor al mayor |
|---|---|
| `ft601_be[0]` a `[3]` | V20, V19, W20, AB20 |
| `ft601_data[0]` a `[7]` | H20, H22, J21, J22, K21, K22, L21, N18 |
| `ft601_data[8]` a `[15]` | M18, L20, L19, M20, M22, M21, N22, N20 |
| `ft601_data[16]` a `[23]` | P15, T21, R16, T20, U17, U20, U21, V22 |
| `ft601_data[24]` a `[31]` | W22, W21, Y22, Y21, AB22, AA21, AB21, AA20 |

## 9. El lado de la PC

Lo hace `lib/ft601.c`, un controlador sobre `libusb`. El FT601 tiene 3 "tuberías" USB:

| Tubería | Dirección | Qué lleva |
|---|---|---|
| `0x02` | PC → FPGA | Los datos |
| `0x82` | FPGA → PC | Los datos |
| `0x01` | PC → FT601 | Un aviso de 20 bytes: "voy a leer N bytes" |

1. **Un solo aviso por lectura**, aunque sea grande.
2. **Siempre hay varias transferencias formadas** en cada dirección: es lo que da la velocidad.
3. **Si la FPGA se detiene a media bandeja de 4 KB, el chip corta la lectura.** Para evitarlo está el
   módulo `bloques`; y si aun así pasa, la PC vuelve a avisar por lo que falta.
4. **Se mandan múltiplos de 4 bytes**, porque la FPGA no revisa `BE`.

El chip está configurado a **100 MHz**, en **modo 245** (FIFO síncrona) y con **1 canal**.

## 10. Diccionario

| Término | Qué es |
|---|---|
| **Modo 245** | El modo que se usa: simple, 1 canal de ida y 1 de vuelta |
| **FIFO** | Fila: el primero que entra es el primero que sale |
| **Bus** | Los cables por donde pasan los datos |
| **Palabra** | Un dato de 32 bits, o sea 4 bytes |
| **Loopback** | Prueba de eco: lo que se manda, se regresa igual |
| **Pipe / endpoint** | "Tubería" USB; hay una por dirección |
| **Backpressure** | "Espérame, estoy lleno" |
| **Turnaround** | Cambiar quién usa los cables |
| **Short packet** | Paquete incompleto; para el USB significa "ya terminé" |

## 11. Fuentes

- [Datasheet FT600/FT601 (FT_001118)](https://www.ftdichip.com/old2020/support/Documents/DataSheets/ICs/DS_FT600Q-FT601Q%20IC%20Datasheet.pdf):
  señales y modo 245 en la sección 3. También hay una [copia preliminar](https://nonprod.docs.rs-online.com/c867/0900766b813d2a7d.pdf).
- [AN_386, Maximize Performance](https://www.ftdichip.com/old2020/support/Documents/AppNotes/AN_386%20FTDI%20FT600%20Maximize%20Performance.pdf): bandejas de 4 KB con doble buffer.
- [AN_412](https://www.ftdichip.com/old2020/support/Documents/AppNotes/AN_412_FT600_FT601%20USB%20Bridge%20chips%20Integration.pdf) y [TN_168](https://www.ftdichip.com/old2020/support/Documents/TechnicalNotes/TN_168_FT600_601%20Errata%20Technical%20Note.pdf): sesiones y paquetes cortos.
