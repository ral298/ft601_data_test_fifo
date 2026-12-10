# Extrae datos del diseno ya ruteado. No ejecutar directo: usar ./reporte_fpga.sh
set dcp [lindex $argv 0]
set sal [lindex $argv 1]
open_checkpoint $dcp

report_utilization               -file $sal/utilizacion.rpt
report_utilization -hierarchical -file $sal/modulos.rpt
report_timing_summary            -file $sal/timing.rpt
report_power                     -file $sal/potencia.rpt

# Peor margen por reloj: total, y solo entre registros (sin los pines)
proc slack {args} {
    set p [get_timing_paths -quiet -max_paths 1 -nworst 1 {*}$args]
    if {[llength $p] == 0} { return "" }
    return [get_property SLACK $p]
}
set f [open $sal/relojes.csv w]
foreach c [get_clocks] {
    set regs [all_registers -quiet -clock $c]
    set ent ""; set sali ""
    if {$regs ne ""} {
        set ent  [slack -delay_type max -from [all_inputs] -to $regs]
        set sali [slack -delay_type max -from $regs -to [all_outputs]]
    }
    puts $f [join [list $c [get_property PERIOD $c] \
        [slack -delay_type max -from $c -to $c] [slack -delay_type min -from $c -to $c] \
        [expr {$regs eq "" ? "" : [slack -delay_type max -from $regs -to $regs]}] $ent $sali] ","]
}
close $f
set p [get_timing_paths -delay_type max -max_paths 1]
set f [open $sal/critico.csv w]
puts $f "[get_property STARTPOINT_PIN $p],[get_property ENDPOINT_PIN $p],[get_property SLACK $p]"
close $f
