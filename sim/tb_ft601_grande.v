`timescale 1ns/1ps
// Testbench grande del loopback FT601 (basado en ft601_test.v).
// El modulo top "ft601" se prueba completo contra un modelo del chip FT601
// (modo FT245 sincrono). Los datos y las pausas los genera numpy; ver correr_sim.py
//
// Reglas del modelo (flanco de subida de ft601_clk):
//   PC->FPGA : una palabra se consume si OE_N=0, RD_N=0 y RXF_N=0
//   FPGA->PC : una palabra se acepta  si WR_N=0 y TXE_N=0; con TXE_N=1 se ignora
module OBUF(output O, input I); assign O = I; endmodule

module tb_ft601_grande;
    parameter MAXN = 1<<20, MAXG = 1<<18;

    reg clk = 0;
    always #5 clk = ~clk;

    reg         sw2 = 0, rxf_n = 1, txe_n = 1;
    wire [31:0] bus;
    wire [3:0]  be;
    wire        oe_n, rd_n, wr_n, rst_n, siwu_n, l1, l2;

    ft601 dut(.clk(clk), .ft601_clk(clk), .user_ld1_n(l1), .user_ld2_n(l2),
        .user_sw1_n(1'b1), .user_sw2_n(sw2), .ft601_rst_n(rst_n), .ft601_data(bus),
        .ft601_be(be), .ft601_rxf_n(rxf_n), .ft601_txe_n(txe_n), .ft601_wr_n(wr_n),
        .ft601_siwu_n(siwu_n), .ft601_rd_n(rd_n), .ft601_oe_n(oe_n));

    reg [31:0] datos [0:MAXN-1];
    reg [15:0] rx_r [0:MAXG-1], rx_g [0:MAXG-1], tx_r [0:MAXG-1], tx_g [0:MAXG-1];
    integer N, BLOQUE, fd, modo;
    integer env = 0, rec = 0, ri = 0, ti = 0, rleft = 0, rgap = 0, tleft = 0, tgap = 0;
    integer limite, quieto = 0, ciclos = 0, errx = 0, ciclos_tx = 0;
    reg activo = 0, acr, act, leyendo = 0;
    reg [1023:0] dir;

    assign bus = (!oe_n) ? datos[env] : 32'hzzzzzzzz;

    initial begin
        if (!$value$plusargs("N=%d", N)) N = 1024;
        if (!$value$plusargs("BLOQUE=%d", BLOQUE)) BLOQUE = 0;  // 0 = duplex libre
        if (!$value$plusargs("MODO=%d", modo)) modo = 0;        // 1 = TXE_N solo tras escribir el bloque
        $readmemh("datos.hex", datos);
        $readmemh("rx_rafaga.hex", rx_r); $readmemh("rx_pausa.hex", rx_g);
        $readmemh("tx_rafaga.hex", tx_r); $readmemh("tx_pausa.hex", tx_g);
        fd = $fopen("salida.hex", "w");
        rleft = rx_r[0]; tleft = tx_r[0];
        #100 sw2 = 1;
        wait (rst_n); repeat (20) @(posedge clk);
        activo = 1;
    end

    always @(posedge clk) if (activo) begin
        ciclos = ciclos + 1; quieto = quieto + 1;
        acr = !oe_n && !rd_n && !rxf_n;
        act = !wr_n && !txe_n;
        if (acr) begin
            if (^bus === 1'bx) errx = errx + 1;
            env = env + 1; rleft = rleft - 1; quieto = 0;
            if (rleft == 0) begin rgap = rx_g[ri]; ri = (ri+1) % MAXG; rleft = rx_r[ri]; end
        end else if (rgap > 0) rgap = rgap - 1;
        if (act) begin
            $fdisplay(fd, "%08x", bus);
            rec = rec + 1; tleft = tleft - 1; quieto = 0; ciclos_tx = ciclos;
            if (tleft == 0) begin tgap = tx_g[ti]; ti = (ti+1) % MAXG; tleft = tx_r[ti]; end
        end else if (tgap > 0) tgap = tgap - 1;

        limite = (BLOQUE == 0) ? N : ((rec / BLOQUE) + 1) * BLOQUE;
        if (limite > N) limite = N;
        // modo 1: al empezar un bloque la PC no lee hasta terminar de escribirlo
        if (act && BLOQUE != 0 && (rec % BLOQUE) == 0) leyendo = 0;
        if (env >= limite || quieto > 3000) leyendo = 1;
        // #6.75: retardo de salida del FT601 (como en el XDC)
        rxf_n <= #6.75 !((env < limite) && (rgap == 0));
        txe_n <= #6.75 !((tgap == 0) && (rec < N) &&
                         (modo == 0 || leyendo));
        if (rec >= N + 16 || quieto > 60000 || (rec >= N && quieto > 2000)) begin
            $display("RES env=%0d rec=%0d x=%0d ciclos=%0d", env, rec, errx, ciclos_tx);
            $fclose(fd); $finish;
        end
    end
endmodule
