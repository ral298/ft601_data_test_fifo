// ============================================================================
// Controlador del FT601, sobre libusb. Sustituye a la libreria D3XX de FTDI, que con
// transferencias en cola a veces pierde un aviso y se queda trabada.
//
// EL CHIP TIENE 3 TUBERIAS:
//   0x02  PC -> FPGA     los datos, tal cual
//   0x82  FPGA -> PC     los datos, tal cual
//   0x01  avisos         20 bytes: "voy a leer N bytes"
//
// COMO SE LOGRA LA VELOCIDAD: siempre hay varias transferencias FORMADAS en cada
// direccion. En cuanto acaba una, el USB sigue con la otra sin esperar al programa.
// Un hilo (el de "eventos") las va reponiendo; Python solo forma y espera.
//
// Para leer se manda UN aviso por toda la lectura. Si el chip la corta antes (paquete
// incompleto), se le avisa otra vez por lo que falte.
// ============================================================================
#include <errno.h>
#include <libusb-1.0/libusb.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define PEDAZO  (64 << 10)      // bytes por transferencia
#define N_SALE  6               // formadas a la vez, PC -> FPGA
#define N_ENTRA 6               //                    FPGA -> PC
#define N_PARTES 64             // arreglos en espera de mandarse

static libusb_context *ctx;
static libusb_device_handle *dev;
static pthread_t hilo;
static pthread_mutex_t M = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t C = PTHREAD_COND_INITIALIZER;
static volatile int vivo;

// ---- PC -> FPGA
static struct libusb_transfer *sale[N_SALE];
static int sale_libre[N_SALE], n_sale;                  // cuantas van en camino
static struct { uint8_t *p; size_t n; } parte[N_PARTES];
static unsigned p_ini, p_fin;                           // cola de arreglos
static size_t p_van;                                    // ya formado del primero
static uint64_t formado, mandado;                       // bytes
static int mal_sale;

// ---- FPGA -> PC
static struct libusb_transfer *entra[N_ENTRA];
static uint8_t *buf_entra[N_ENTRA];
static int entra_libre[N_ENTRA], n_entra;
static uint8_t *destino;
static size_t total, recibido, pedido;                  // pedido = bytes formados y sin llegar
static int mal_entra, una_sola, ya_una;
static uint32_t avisos, cortes, reavisos;

static void LIBUSB_CALL aviso_listo(struct libusb_transfer *t) { (void)t; }

// "Voy a leer n bytes"
static int avisar(uint32_t n, uint8_t orden) {
    uint8_t *b = calloc(1, 20);
    uint32_t id = ++avisos;
    memcpy(b, &id, 4);  b[4] = 0x82;  b[5] = orden;  memcpy(b + 8, &n, 4);
    struct libusb_transfer *t = libusb_alloc_transfer(0);
    libusb_fill_bulk_transfer(t, dev, 0x01, b, 20, aviso_listo, NULL, 1000);
    t->flags = LIBUSB_TRANSFER_FREE_BUFFER | LIBUSB_TRANSFER_FREE_TRANSFER;
    int e = libusb_submit_transfer(t);
    if (e) libusb_free_transfer(t);
    return e;
}

// ------------------------------------------------------------ Formar (con M tomado)
static void LIBUSB_CALL sale_lista(struct libusb_transfer *t);
static void LIBUSB_CALL entra_lista(struct libusb_transfer *t);

static void formar_sale(void) {
    for (int i = 0; i < N_SALE && p_ini != p_fin && !mal_sale; i++) {
        if (!sale_libre[i]) continue;
        unsigned k = p_ini % N_PARTES;
        size_t n = parte[k].n - p_van;
        if (n > PEDAZO) n = PEDAZO;
        libusb_fill_bulk_transfer(sale[i], dev, 0x02, parte[k].p + p_van, n, sale_lista, (void *)(intptr_t)i, 0);
        int e = libusb_submit_transfer(sale[i]);
        if (e) { mal_sale = e; return; }
        sale_libre[i] = 0;  n_sale++;  p_van += n;
        if (p_van == parte[k].n) { p_ini++; p_van = 0; }
    }
}

static void formar_entra(void) {
    for (int i = 0; i < N_ENTRA && recibido + pedido < total && !mal_entra && !ya_una; i++) {
        if (!entra_libre[i]) continue;
        if (una_sola && n_entra) return;
        size_t n = (total - recibido - pedido + 1023) & ~(size_t)1023;      // paquetes completos
        if (n > PEDAZO) n = PEDAZO;
        libusb_fill_bulk_transfer(entra[i], dev, 0x82, buf_entra[i], n, entra_lista, (void *)(intptr_t)i, 0);
        int e = libusb_submit_transfer(entra[i]);
        if (e) { mal_entra = e; return; }
        entra_libre[i] = 0;  n_entra++;  pedido += n;
    }
}

// ------------------------------------------------------------ Cuando acaba una
static void LIBUSB_CALL sale_lista(struct libusb_transfer *t) {
    pthread_mutex_lock(&M);
    sale_libre[(intptr_t)t->user_data] = 1;  n_sale--;
    mandado += t->actual_length;
    if (t->status != LIBUSB_TRANSFER_COMPLETED || t->actual_length != t->length)
        mal_sale = 100 + t->status;
    formar_sale();
    pthread_cond_broadcast(&C);
    pthread_mutex_unlock(&M);
}

static void LIBUSB_CALL entra_lista(struct libusb_transfer *t) {
    pthread_mutex_lock(&M);
    entra_libre[(intptr_t)t->user_data] = 1;  n_entra--;
    pedido -= t->length;
    size_t n = t->actual_length;
    if (n > total - recibido) n = total - recibido;
    if (n) { memcpy(destino + recibido, t->buffer, n); recibido += n; }
    if (t->status == LIBUSB_TRANSFER_COMPLETED) {
        if (una_sola && n) ya_una = 1;
        else if (t->actual_length < t->length && recibido < total) {
            cortes++;                           // el chip la corto: avisar por lo que falta
            avisar(total - recibido, 1);
        }
        formar_entra();
    } else if (t->status != LIBUSB_TRANSFER_CANCELLED)
        mal_entra = 100 + t->status;
    pthread_cond_broadcast(&C);
    pthread_mutex_unlock(&M);
}

static void *eventos(void *x) {
    struct timeval tv = {0, 100000};
    while (vivo) libusb_handle_events_timeout(ctx, &tv);
    return x;
}

// Espera un cambio, a lo mas ms. Regresa 0 si lo hubo. (con M tomado)
static int esperar(int ms) {
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    t.tv_nsec += (ms % 1000) * 1000000L;  t.tv_sec += ms / 1000 + t.tv_nsec / 1000000000L;
    t.tv_nsec %= 1000000000L;
    return pthread_cond_timedwait(&C, &M, &t);
}

static void cancelar_entra(void) {
    for (int i = 0; i < N_ENTRA; i++) if (!entra_libre[i]) libusb_cancel_transfer(entra[i]);
    for (int k = 0; n_entra && k < 20; k++) esperar(100);
}

static void cancelar_sale(void) {
    p_ini = p_fin;  p_van = 0;
    for (int i = 0; i < N_SALE; i++) if (!sale_libre[i]) libusb_cancel_transfer(sale[i]);
    for (int k = 0; n_sale && k < 20; k++) esperar(100);
    formado = mandado = 0;  mal_sale = 0;
}

// ============================================================ Lo que llama Python
// 0 = bien   1 = no esta conectado   2 = no se pudo abrir
int ft_abrir(void) {
    if (libusb_init(&ctx)) return 2;
    libusb_device **l;
    ssize_t n = libusb_get_device_list(ctx, &l);
    int e = 1;
    for (ssize_t i = 0; i < n && e == 1; i++) {
        struct libusb_device_descriptor d;
        if (!libusb_get_device_descriptor(l[i], &d) && d.idVendor == 0x0403 && d.idProduct == 0x601f)
            e = libusb_open(l[i], &dev) ? 2 : 0;
    }
    libusb_free_device_list(l, 1);
    if (!e && (libusb_claim_interface(dev, 0) || libusb_claim_interface(dev, 1))) {
        libusb_close(dev);
        e = 2;
    }
    if (e) { libusb_exit(ctx); return e; }
    for (int i = 0; i < N_SALE; i++)  { sale[i] = libusb_alloc_transfer(0);  sale_libre[i] = 1; }
    for (int i = 0; i < N_ENTRA; i++) { entra[i] = libusb_alloc_transfer(0); entra_libre[i] = 1;
                                        if (!buf_entra[i]) buf_entra[i] = malloc(PEDAZO); }
    n_sale = n_entra = 0;  p_ini = p_fin = 0;  p_van = 0;  formado = mandado = 0;
    mal_sale = mal_entra = 0;  total = recibido = pedido = 0;
    vivo = 1;
    pthread_create(&hilo, NULL, eventos, NULL);
    avisar(0, 3);                               // olvida lecturas anteriores
    return 0;
}

void ft_cerrar(void) {
    if (!vivo) return;
    pthread_mutex_lock(&M);
    cancelar_entra();
    cancelar_sale();
    pthread_mutex_unlock(&M);
    vivo = 0;
    pthread_join(hilo, NULL);
    int limpio = !n_sale && !n_entra;           // si no, mejor no liberar nada
    for (int i = 0; limpio && i < N_SALE; i++)  libusb_free_transfer(sale[i]);
    for (int i = 0; limpio && i < N_ENTRA; i++) libusb_free_transfer(entra[i]);
    libusb_release_interface(dev, 1);
    libusb_release_interface(dev, 0);
    libusb_close(dev);
    if (limpio) libusb_exit(ctx);
}

int ft_reiniciar(void) { return libusb_reset_device(dev); }

// Forma un arreglo para mandarlo y regresa DE INMEDIATO. El arreglo no se debe tocar
// hasta que ft_salio(numero) diga que ya. Regresa su numero, o < 0 si hay error.
int64_t ft_mandar(uint8_t *p, size_t n) {
    pthread_mutex_lock(&M);
    int64_t r = -1;
    if (!mal_sale && p_fin - p_ini < N_PARTES) {
        parte[p_fin % N_PARTES].p = p;  parte[p_fin % N_PARTES].n = n;
        if (n) p_fin++;
        formado += n;
        r = formado;
        formar_sale();
    }
    pthread_mutex_unlock(&M);
    return r;
}

// Espera a que salga todo hasta ese numero. ms = tiempo maximo SIN AVANCE.
// 0 = ya   -1 = se acabo el tiempo   otro = error
int ft_salio(int64_t numero, int ms) {
    pthread_mutex_lock(&M);
    int r = 0, quieto = 0;
    uint64_t antes = mandado;
    while ((int64_t)mandado < numero && !mal_sale && quieto < ms) {
        if (esperar(100)) quieto += 100;
        if (mandado != antes) { antes = mandado; quieto = 0; }
    }
    if (mal_sale) r = mal_sale;
    else if ((int64_t)mandado < numero) r = -1;
    if (r) cancelar_sale();
    pthread_mutex_unlock(&M);
    return r;
}

// Lee n bytes. Con una=1 regresa con lo primero que llegue. ms = tiempo maximo SIN
// AVANCE. Regresa cuantos bytes llegaron (los que sean), o < 0 si hubo error.
int64_t ft_leer(uint8_t *p, size_t n, int ms, int una) {
    pthread_mutex_lock(&M);
    destino = p;  total = n;  recibido = pedido = 0;  mal_entra = 0;  una_sola = una;  ya_una = 0;
    avisar(n, 1);
    formar_entra();
    size_t antes = 0;
    for (int quieto = 0; recibido < total && !ya_una && !mal_entra && quieto < ms; ) {
        if (esperar(ms < 100 ? ms : 100)) quieto += 100;
        if (recibido != antes) { antes = recibido; quieto = 0; }
        // medio segundo sin nada: por si se perdio el aviso, repetirlo
        else if (quieto && quieto % 500 == 0 && quieto < ms && !una) { reavisos++; avisar(total - recibido, 1); }
    }
    int64_t r = mal_entra ? -mal_entra : (int64_t)recibido;
    if (n_entra) cancelar_entra();
    if (r >= 0) r = recibido;
    total = recibido = pedido = 0;
    pthread_mutex_unlock(&M);
    return r;
}

// Para ver como va: lecturas cortadas por el chip, y avisos repetidos
uint32_t ft_cortes(void)   { return cortes; }
uint32_t ft_reavisos(void) { return reavisos; }
