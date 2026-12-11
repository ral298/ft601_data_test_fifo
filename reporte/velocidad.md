# Velocidad del FT601 con la FIFO

Medido el 2026-12-10 23:06. USB conectado a 5 Gbit/s.

La PC manda números al azar, la FPGA los guarda en su FIFO y los regresa. Se manda y se lee al mismo tiempo, y se compara cada número.

| Dato | Valor |
|---|---:|
| **Velocidad máxima medida, por sentido** | **180.9 MB/s** |
| Ida + vuelta | 361.7 MB/s |
| Máximo teórico por sentido | 200 MB/s |
| Aprovechamiento del bus | 90.4 % |
| Palabras de 32 bits comprobadas | 943,690,752 |
| Palabras con error | 0 |

## Según el tamaño de la transferencia

| Palabras de 32 bits | Tamaño | MB/s por sentido | Desviación | Mínimo | Máximo | Ida y vuelta (µs) | Errores |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,024 | 4 KB | 21.4 | 0.7 | 20.5 | 22.5 | 192 | 0 |
| 4,096 | 16 KB | 66.3 | 0.3 | 66.0 | 66.9 | 247 | 0 |
| 16,384 | 64 KB | 120.1 | 0.4 | 119.6 | 120.7 | 545 | 0 |
| 32,768 | 128 KB | 142.9 | 0.1 | 142.7 | 143.1 | 917 | 0 |
| 65,536 | 256 KB | 158.5 | 0.2 | 158.2 | 158.8 | 1,654 | 0 |
| 131,072 | 512 KB | 167.5 | 0.2 | 167.1 | 167.8 | 3,130 | 0 |
| 262,144 | 1 MB | 174.0 | 0.2 | 173.6 | 174.3 | 6,025 | 0 |
| 1,048,576 | 4 MB | 178.9 | 0.2 | 178.4 | 179.0 | 23,444 | 0 |
| 4,194,304 | 16 MB | 180.9 | 0.3 | 180.1 | 181.0 | 92,760 | 0 |

Media de 10 mediciones de 0.3 s o más. Desviación estándar muestral. 1 MB/s = 10⁶ bytes/s; en los tamaños, 1 KB = 1024 bytes, y 1 palabra = 4 bytes. El tiempo es solo de USB + FPGA: no cuenta generar los números ni compararlos.

**Máximo teórico:** 32 bits × 100 MHz = 400 MB/s. Como el bus es compartido y todo lo que va regresa, quedan 200 MB/s por sentido.

![Velocidad](velocidad.png)
