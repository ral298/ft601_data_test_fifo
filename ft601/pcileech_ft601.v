//
// PCILeech FPGA.
//
// FT601 / FT245 controller module (v4).
//
// (c) Ulf Frisk, 2017-2024
// Author: Ulf Frisk, pcileech@frizk.net
//

`timescale 1ns / 1ps

module pcileech_ft601(
    input               clk,
    input               rst,
    // TO/FROM PADS
    output [3:0]        FT601_BE,
    inout [31:0]        FT601_DATA,
    input               FT601_RXF_N,
    input               FT601_TXE_N,
    output reg          FT601_OE_N,
    output reg          FT601_RD_N,
    output reg          FT601_WR_N,
    output reg          FT601_SIWU_N,
    // TO/FROM FIFO
    output reg [31:0]   dout,
    output reg          dout_valid,
    input [31:0]        din,
    input               din_wr_en,
    output              din_req_data,
    input               rx_ok,          // 1 = la FIFO tiene espacio para recibir
    input               tx_hay          // 1 = hay algo que mandar
    );
    
    initial begin
        FT601_OE_N   <= 1'b1;
        FT601_RD_N   <= 1'b1;
        FT601_WR_N   <= 1'b1;
        FT601_SIWU_N <= 1'b1;
        dout_valid   <= 1'b0;
        dout         <= 32'h00000000;
    end

    `define S_FT601_IDLE         4'h0
    `define S_FT601_RX_WAIT1     4'h2
    `define S_FT601_RX_WAIT2     4'h3
    `define S_FT601_RX_WAIT3     4'h4
    `define S_FT601_RX_ACTIVE    4'h5
    `define S_FT601_RX_COOLDOWN1 4'h6
    `define S_FT601_RX_COOLDOWN2 4'h7
    `define S_FT601_TX_WAIT1     4'h8
    `define S_FT601_TX_WAIT2     4'h9
    `define S_FT601_TX_ACTIVE    4'ha
    `define S_FT601_TX_COOLDOWN1 4'hb
    `define S_FT601_TX_COOLDOWN2 4'hc

    reg [31:0]      FT601_DATA_OUT[4:0];
    wire            FWD;
    reg OE;
	 //assign             OE                  = 1'b1;
	 reg [2:0] data_queue_count;
    //assign        data_queue_count    = 0;     
	 (* fsm_safe_state = "default_state" *) reg [3:0]state;
    //assign [3:0]       state               = `S_FT601_IDLE;



    // -------------------------------------------------------------------------
    // FT245 RX / DATA INPUT BELOW:
    // -------------------------------------------------------------------------

    always @ ( posedge clk,posedge rst )
        begin
            if(rst)begin
                dout_valid   <= 1'b0;
                dout         <= 32'h00000000;
                
            end
            else
            begin
                dout_valid      <= !rst && !FT601_RXF_N && (state == `S_FT601_RX_ACTIVE);
                dout[7:0]       <= FT601_DATA[31:24];
                dout[15:8]      <= FT601_DATA[23:16];
                dout[23:16]     <= FT601_DATA[15:8];
                dout[31:24]     <= FT601_DATA[7:0];
            end
        end



    // -------------------------------------------------------------------------
    // FT245 TX / DATA OUTPUT BELOW:
    // -------------------------------------------------------------------------        
    // Copia interna de ~FT601_WR_N (el registro original esta en el pad, IOB).
    (* DONT_TOUCH = "TRUE" *) reg wr_activo;
    // Pedidos a la FIFO que aun no llegan (la FIFO responde en 2 ciclos).
    reg       req_d1, req_d2;
    reg [2:0] tx_ocioso;        // ciclos seguidos en TX_ACTIVE sin nada que enviar
    wire      tx_ceder = (tx_ocioso >= 3'd4) && !din_wr_en && !FT601_RXF_N && rx_ok;
    // WR_N bajo el proximo ciclo solo si habra una palabra valida en DATA_OUT[0].
    wire      wr_siguiente = (state == `S_FT601_TX_ACTIVE) && !FT601_TXE_N && (din_wr_en || (data_queue_count > wr_activo));
    assign FT601_BE     = OE ? 4'b1111 : 4'bzzzz;
    assign FT601_DATA   = OE ? {FT601_DATA_OUT[0][7:0], FT601_DATA_OUT[0][15:8], FT601_DATA_OUT[0][23:16], FT601_DATA_OUT[0][31:24]} : 32'hzzzzzzzz;
    assign din_req_data = !rst && ((state == `S_FT601_TX_WAIT2) || (state == `S_FT601_TX_ACTIVE)) && ((data_queue_count + req_d1 + req_d2) < 4'd5); // cola + pedidos en camino <= 5
    assign FWD          = !FT601_TXE_N && wr_activo;   // el FT601 acepta la palabra en este flanco
	 integer i_dataout;
    always @ ( posedge clk) begin//,posedge rst ) begin
        if ( rst ) begin  // antes tambien se borraba la cola tras 15 ciclos con TXE_N alto: perdia 4 palabras
            data_queue_count    <= 0;
            FT601_DATA_OUT[0]   <= 32'h0;
            FT601_DATA_OUT[1]   <= 32'h0;
            FT601_DATA_OUT[2]   <= 32'h0;
            FT601_DATA_OUT[3]   <= 32'h0;
            FT601_DATA_OUT[4]   <= 32'h0;//32'h66665555;
        end
        else begin
            data_queue_count    <= data_queue_count + (din_wr_en ? 3'b001 : 3'b000) - ((FWD && (data_queue_count>0))	? 3'b001 : 3'b000);
            if ( FWD ) begin
					 /*
					 for (i_dataout = 0; i_dataout <15 ; i_dataout = i_dataout + 1) begin
							if ( data_queue_count > i_dataout ) begin
								FT601_DATA_OUT[i_dataout] <= FT601_DATA_OUT[i_dataout+1];
							end
					 end
					 */
                if ( data_queue_count > 0 ) begin
                    FT601_DATA_OUT[0] <= FT601_DATA_OUT[1];
                end
                if ( data_queue_count > 1 ) begin
                    FT601_DATA_OUT[1] <= FT601_DATA_OUT[2];
                end
                if ( data_queue_count > 2 ) begin
                    FT601_DATA_OUT[2] <= FT601_DATA_OUT[3];
                end
                if ( data_queue_count > 3 ) begin
                    FT601_DATA_OUT[3] <= FT601_DATA_OUT[4];
                end
            end
            if ( din_wr_en ) begin
                FT601_DATA_OUT[data_queue_count - ((FWD && (data_queue_count>0))	? 3'b001 : 3'b000)] <= din; // - (FWD ? 3'b001 : 3'b000)
            end
        end
    end



    // -------------------------------------------------------------------------
    // FT245 main control below:
    // -------------------------------------------------------------------------

    always @ ( posedge clk,posedge rst )
    begin
        if(rst)begin
            OE           <= 1'b1;
            FT601_OE_N   <= 1'b1;
            FT601_RD_N   <= 1'b1;
            FT601_WR_N   <= 1'b1;
            FT601_SIWU_N <= 1'b1;
            wr_activo    <= 1'b0;
            req_d1       <= 1'b0;
            req_d2       <= 1'b0;
            tx_ocioso    <= 3'd0;
        end
        else
        begin
        
            OE          <=  (FT601_RXF_N || ((state != `S_FT601_RX_ACTIVE) && (state != `S_FT601_RX_WAIT3) && (state != `S_FT601_RX_WAIT2) && (state != `S_FT601_RX_COOLDOWN1) && (state != `S_FT601_RX_COOLDOWN2)));
            FT601_OE_N  <=  (rst || FT601_RXF_N || ((state != `S_FT601_RX_ACTIVE) && (state != `S_FT601_RX_WAIT3) && (state != `S_FT601_RX_WAIT2)));
            FT601_RD_N  <=  (rst || FT601_RXF_N || !rx_ok || ((state != `S_FT601_RX_ACTIVE) && (state != `S_FT601_RX_WAIT3)));
            FT601_WR_N  <=  !wr_siguiente;
            wr_activo   <=  wr_siguiente;
            req_d1      <=  din_req_data;
            req_d2      <=  req_d1;
            tx_ocioso   <=  ((state != `S_FT601_TX_ACTIVE) || din_wr_en || (data_queue_count != 0)) ? 3'd0 :
                            (tx_ocioso == 3'd7) ? 3'd7 : tx_ocioso + 3'd1;
				//FT601_WR_N  <=  !(!rst && !FT601_TXE_N && (((state == `S_FT601_TX_WAIT2) ||(state == `S_FT601_TX_ACTIVE)) && FWD &&( din_wr_en || data_queue_count > 0) && predic ));// este solo es jala con el mismo ciclo ,pero no con asincrono 2 relojes
				//FT601_WR_N  <=  !(!rst && !FT601_TXE_N && ((state == `S_FT601_TX_WAIT2) || ((state == `S_FT601_TX_ACTIVE) && (din_wr_en || (data_queue_count > 1)))));
        end
    end
    always @ ( posedge clk,posedge rst )
        if ( rst )
            begin
                state <= `S_FT601_IDLE;
            end
        else case ( state )
            // ----------------------------------------------------------------
            // IDLE STATE:
            // RX are prioritized above TX in case both options are available. 
            // ----------------------------------------------------------------
            `S_FT601_IDLE:
                if ( !FT601_RXF_N && rx_ok )
                    state <= `S_FT601_RX_WAIT1;
                else if ( !FT601_TXE_N && (tx_hay || data_queue_count != 0) ) // sin nada que mandar, mejor esperar aqui
                    state <= `S_FT601_TX_WAIT1;
            // ----------------------------------------------------------------
            // RX DATA FROM THE FT601:
            // Si la FIFO esta casi llena (rx_ok = 0) se deja de leer al FT601.
            // ----------------------------------------------------------------
            `S_FT601_RX_WAIT1:
                state <= FT601_RXF_N ? `S_FT601_RX_COOLDOWN1 : `S_FT601_RX_WAIT2;
            `S_FT601_RX_WAIT2:
                state <= FT601_RXF_N ? `S_FT601_RX_COOLDOWN1 : `S_FT601_RX_WAIT3;
            `S_FT601_RX_WAIT3:
                state <= FT601_RXF_N ? `S_FT601_RX_COOLDOWN1 : `S_FT601_RX_ACTIVE;
            `S_FT601_RX_ACTIVE:
                state <= (FT601_RXF_N || !rx_ok) ? `S_FT601_RX_COOLDOWN1 : `S_FT601_RX_ACTIVE;
            `S_FT601_RX_COOLDOWN1:
                state <= `S_FT601_RX_COOLDOWN2;
            `S_FT601_RX_COOLDOWN2:
                state <= `S_FT601_IDLE;
            // ----------------------------------------------------------------
            // TX DATA TO THE FT601:
            // ----------------------------------------------------------------
            `S_FT601_TX_WAIT1:
                state <= FT601_TXE_N ? `S_FT601_TX_COOLDOWN1 : `S_FT601_TX_WAIT2;
            `S_FT601_TX_WAIT2:
                state <= FT601_TXE_N ? `S_FT601_TX_COOLDOWN1 : `S_FT601_TX_ACTIVE;
            `S_FT601_TX_ACTIVE:
                //state <= (FT601_TXE_N || (!din_wr_en && (data_queue_count <= 1))) ? `S_FT601_TX_COOLDOWN1 : `S_FT601_TX_ACTIVE;
					 state <= (FT601_TXE_N || tx_ceder) ? `S_FT601_TX_COOLDOWN1 : `S_FT601_TX_ACTIVE;//|| (!din_wr_en )
            `S_FT601_TX_COOLDOWN1:
                state <= `S_FT601_TX_COOLDOWN2;
            `S_FT601_TX_COOLDOWN2:
                state   <= `S_FT601_IDLE;
            default:        // nunca deberia pasar; si pasa, no quedarse trabado
                state   <= `S_FT601_IDLE;
        endcase

endmodule
