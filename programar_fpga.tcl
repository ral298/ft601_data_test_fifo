# Programa la SRAM de la FPGA por JTAG (volatil: no toca la flash SPI).
# No ejecutar directo: usar ./programar_fpga.sh
#   vivado -mode batch -source programar_fpga.tcl -tclargs <archivo.bit>
set bitfile [file normalize [lindex $argv 0]]
set esperado xc7a75t

if {![file isfile $bitfile]} { puts "ERROR: no existe $bitfile"; exit 1 }

if {[catch {
    open_hw_manager
    connect_hw_server -url localhost:3121

    # Buscar la FPGA en todos los cables JTAG conectados
    set encontrado ""
    foreach t [get_hw_targets -quiet] {
        if {[catch {open_hw_target $t} e]} { puts "AVISO: no se pudo abrir $t: $e"; continue }
        foreach d [get_hw_devices -quiet] {
            if {[string match "${esperado}*" [get_property PART $d]]} { set encontrado $d; break }
        }
        if {$encontrado ne ""} { break }
        close_hw_target
    }
    if {$encontrado eq ""} { error "no se encontro ninguna $esperado por JTAG (revisa cable y alimentacion)" }

    puts ">>> Programando $encontrado con $bitfile"
    current_hw_device $encontrado
    set_property PROGRAM.FILE $bitfile $encontrado
    program_hw_devices $encontrado
    refresh_hw_device -quiet -update_hw_probes false $encontrado

    if {[get_property REGISTER.CONFIG_STATUS.BIT14_DONE_PIN $encontrado] != 1} {
        error "la FPGA no levanto DONE"
    }
    close_hw_target
    disconnect_hw_server
} err]} {
    puts "ERROR: $err"
    exit 1
}
puts ">>> OK: FPGA programada (DONE=1)"
exit 0
