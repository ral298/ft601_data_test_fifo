# Reporte de la FPGA

- **FPGA:** xc7a75tfgg484-2
- **Vivado:** 2025.1
- **Diseño compilado:** 2026-12-09 21:52
- **Reporte generado:** 2026-12-09 21:55

## 1. Recursos usados

| Recurso                 | Usado | Disponible | % usado | % antes |
|-------------------------|------:|-----------:|--------:|--------:|
| LUT                     | 2,176 |     47,200 |   4.61% |  46.05% |
|   - como lógica         | 1,958 |     47,200 |   4.15% |  45.59% |
|   - como memoria        |   218 |     19,000 |   1.15% |   1.15% |
| Flip-flops              | 3,628 |     94,400 |   3.84% |  73.34% |
| Slices                  | 1,209 |     15,850 |   7.63% |  99.32% |
| Block RAM (36 Kb)       |    40 |        105 |  38.10% |   7.62% |
| DSP                     |     0 |        180 |   0.00% |   0.00% |
| Pines de E/S            |    48 |        285 |  16.84% |  16.84% |
| Buffers de reloj (BUFG) |     3 |         32 |   9.38% |   9.38% |
| MMCM                    |     0 |          6 |   0.00% |   0.00% |
| PLL                     |     0 |          6 |   0.00% |   0.00% |

"% antes" es la compilación del proyecto en ft601.runs/impl_1.

## 2. Recursos por módulo

| Módulo              |   LUT | Flip-flops | Block RAM |
|---------------------|------:|-----------:|----------:|
| Controlador FT601   |   151 |        183 |         0 |
| FIFO de loopback    |    90 |         78 |        32 |
| Top (ft601.v)       |    33 |        101 |         0 |
| Depuración: ILA 0   |   692 |      1,231 |         4 |
| Depuración: ILA 1   |   738 |      1,282 |         4 |
| Depuración: dbg_hub |   473 |        753 |         0 |
| TOTAL               | 2,176 |      3,628 |        40 |

La depuración (ILA) ocupa el 87% de las LUT y el 90% de los flip-flops usados. Sin ella, el diseño son 273 LUT, 362 flip-flops y 32 Block RAM.

## 3. Relojes y frecuencias

| Reloj                  | Frecuencia | Máx. interna | Margen setup | Margen hold |
|------------------------|-----------:|-------------:|-------------:|------------:|
| clk (sistema)          |  100.0 MHz |    158.4 MHz |     3.688 ns |    0.058 ns |
| ft601_clk (bus FT601)  |  100.0 MHz |    130.5 MHz |     0.062 ns |    0.047 ns |
| TCK (JTAG, depuración) |   30.3 MHz |    175.2 MHz |    27.293 ns |    0.100 ns |

"Frecuencia" es la definida en el .xdc, no una medición. "Máx. interna" es la que aguantaría la lógica entre registros, sin contar los pines.

| Timing global    |    Ahora |    Antes |
|------------------|---------:|---------:|
| ¿Cumple?         |       Sí |       Sí |
| WNS (peor setup) | 0.062 ns | 0.005 ns |
| WHS (peor hold)  | 0.047 ns | 0.065 ns |
| Rutas que fallan |        0 |        0 |

Ruta más justa: `i_pcileech_ft601/OE_reg/C` → `ft601_data[1]` (margen 0.062 ns).

En ft601_clk el margen es de 0.062 ns en pines de salida, 1.266 ns en pines de entrada y 2.338 ns en la lógica interna.

## 4. Ancho de banda teórico del bus FT601

| Concepto                             |    Valor |
|--------------------------------------|---------:|
| Ancho del bus                        |  32 bits |
| Reloj                                |  100 MHz |
| Un solo sentido                      | 400 MB/s |
| Loopback (ida y vuelta), por sentido | 200 MB/s |

La velocidad real se mide con: `python3 test_ft601_stress.py --batches 10000`

## 5. Potencia estimada

| Concepto             |   Ahora |   Antes |
|----------------------|--------:|--------:|
| Total                | 0.170 W | 0.351 W |
| Dinámica             | 0.071 W | 0.254 W |
| Estática             | 0.099 W | 0.098 W |
| Temperatura del chip | 25.5 °C | 25.9 °C |

Es una estimación de Vivado (confianza: Low), no una medición.

## Detalle completo

- `build/utilizacion.rpt`
- `build/modulos.rpt`
- `build/timing.rpt`
- `build/potencia.rpt`

Para regenerarlo: `./reporte_fpga.sh`
