PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
PULSE_VOL = $4000
PULSE_BEND = $4001
PULSE_LO  = $4002
PULSE_HI  = $4003
APUSTATUS = $4015
DMCFREQ   = $4010
JOY1      = $4016
JOY2      = $4017               ; write: APU frame counter

BTN_A      = $80
BTN_B      = $40
BTN_SELECT = $20
BTN_START  = $10
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

.macro ppu_addr addr
    lda #>(addr)
    sta PPUADDR
    lda #<(addr)
    sta PPUADDR
.endmacro
