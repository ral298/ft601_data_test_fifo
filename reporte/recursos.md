# Reporte de la FPGA

- **FPGA:** xc7a75tfgg484-2
- **Vivado:** 2025.1
- **Diseño compilado:** 2026-12-10 21:30
- **Reporte generado:** 2026-12-10 22:47

## 1. Recursos usados

| Recurso                 | Usado | Disponible | % usado |
|-------------------------|------:|-----------:|--------:|
| LUT                     | 2,226 |     47,200 |   4.72% |
|   - como lógica         | 2,008 |     47,200 |   4.25% |
|   - como memoria        |   218 |     19,000 |   1.15% |
| Flip-flops              | 3,632 |     94,400 |   3.85% |
| Slices                  | 1,165 |     15,850 |   7.35% |
| Block RAM (36 Kb)       |    40 |        105 |  38.10% |
| DSP                     |     0 |        180 |   0.00% |
| Pines de E/S            |    48 |        285 |  16.84% |
| Buffers de reloj (BUFG) |     3 |         32 |   9.38% |
| MMCM                    |     0 |          6 |   0.00% |
| PLL                     |     0 |          6 |   0.00% |

## 2. Recursos por módulo

| Módulo              |   LUT | Flip-flops | Block RAM |
|---------------------|------:|-----------:|----------:|
| Controlador FT601   |   163 |        175 |         0 |
| FIFO de loopback    |    89 |         78 |        32 |
| Bloques de 4 KB     |    65 |         39 |         0 |
| Top (ft601.v)       |    10 |         74 |         0 |
| Depuración: ILA 0   |   689 |      1,231 |         4 |
| Depuración: ILA 1   |   738 |      1,282 |         4 |
| Depuración: dbg_hub |   473 |        753 |         0 |
| TOTAL               | 2,226 |      3,632 |        40 |

La depuración (ILA) ocupa el 85% de las LUT y el 90% de los flip-flops usados. Sin ella, el diseño son 326 LUT, 366 flip-flops y 32 Block RAM.

## 3. Relojes y frecuencias

| Reloj                  | Frecuencia | Máx. interna | Margen setup | Margen hold |
|------------------------|-----------:|-------------:|-------------:|------------:|
| clk (sistema)          |  100.0 MHz |    189.9 MHz |     4.735 ns |    0.090 ns |
| ft601_clk (bus FT601)  |  100.0 MHz |    116.3 MHz |     0.381 ns |    0.049 ns |
| TCK (JTAG, depuración) |   30.3 MHz |    178.9 MHz |    27.410 ns |    0.063 ns |

"Frecuencia" es la definida en el .xdc, no una medición. "Máx. interna" es la que aguantaría la lógica entre registros, sin contar los pines.

| Timing global    |    Valor |
|------------------|---------:|
| ¿Cumple?         |       Sí |
| WNS (peor setup) | 0.381 ns |
| WHS (peor hold)  | 0.049 ns |
| Rutas que fallan |        0 |

Ruta más justa: `i_pcileech_ft601/OE_reg/C` → `ft601_data[6]` (margen 0.381 ns).

En ft601_clk el margen es de 0.381 ns en pines de salida, 1.415 ns en pines de entrada y 1.400 ns en la lógica interna.

## 4. Ancho de banda teórico del bus FT601

| Concepto                             |    Valor |
|--------------------------------------|---------:|
| Ancho del bus                        |  32 bits |
| Reloj                                |  100 MHz |
| Un solo sentido                      | 400 MB/s |
| Loopback (ida y vuelta), por sentido | 200 MB/s |

La velocidad real se mide con: `python3 medir_velocidad.py`

## 5. Potencia estimada

| Concepto             |   Valor |
|----------------------|--------:|
| Total                | 0.153 W |
| Dinámica             | 0.054 W |
| Estática             | 0.099 W |
| Temperatura del chip | 25.4 °C |

Es una estimación de Vivado (confianza: Low), no una medición.

## Detalle completo

- `build/utilizacion.rpt`
- `build/modulos.rpt`
- `build/timing.rpt`
- `build/potencia.rpt`

Para regenerarlo: `./reporte_fpga.sh`
