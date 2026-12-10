# Sintesis + implementacion sin abrir el proyecto (no toca ft601.runs).
# Uso: ./compilar_fpga.sh
set raiz [lindex $argv 0]
set sal  $raiz/build
set_part xc7a75tfgg484-2
read_verilog [list $raiz/ft601/ft601_loopback.v $raiz/ft601/pcileech_ft601.v $raiz/ft601/ft601.v]
read_xdc $raiz/ft601/pcileech_100t484_x1_captaindma_100t.xdc
synth_design -top ft601 -part xc7a75tfgg484-2
opt_design
place_design
phys_opt_design
route_design
write_checkpoint -force $sal/ft601_routed.dcp   ;# lo usa reporte_fpga.sh
report_timing_summary -file $sal/timing.rpt
report_utilization    -file $sal/utilizacion.rpt
set wns [get_property SLACK [get_timing_paths -delay_type max]]
set whs [get_property SLACK [get_timing_paths -delay_type min]]
puts ">>> TIMING: WNS=$wns ns  WHS=$whs ns"
if {$wns < 0 || $whs < 0} { puts "ERROR: no cumple timing, no se genera el .bit"; exit 1 }
write_debug_probes -force $sal/ft601.ltx
write_bitstream -force $sal/ft601.bit
