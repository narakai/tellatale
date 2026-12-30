; All heroes against all foes. Left and right change the hero, up and down the foe.
; Each figure is background tiles plus sprites for the extra colours: see pack.py.

.include "nes.inc"
.include "figures.inc"

OAMADDR = $2003
OAMDMA  = $4014
oam     = $0200
CTRL_ON = %10001000             ; NMI on, background from $0000, sprites from $1000
MASK_ON = %00011110

.segment "HEADER"               ; NES 2.0
    .byte "NES", $1A, 2, 0      ; 32 KB PRG, no CHR-ROM
    .byte $01, $08, 0, 0, 0     ; no mapper, vertical mirroring
    .byte 7                     ; 8 KB CHR-RAM
    .byte 0, 0, 0, 0

.zeropage
frame:   .res 1
pad:     .res 1
pressed: .res 1
hero:    .res 1                 ; 0-3
foe:     .res 1                 ; 0-6
ptr:     .res 2
size:    .res 7                 ; the figure being drawn: the first bytes of its data
wide     = size
high     = size+1
tiles    = size+2
patterns = size+3
sprites  = size+4
where    = size+5               ; high, low
next:    .res 1                 ; free byte in oam
count:   .res 1
who:     .res 1                 ; 0 hero, 1 foe
attr:    .res 32

.code
reset:
    sei
    cld
    ldx #$40
    stx JOY2
    ldx #$FF
    txs
    inx
    stx PPUCTRL
    stx PPUMASK
    stx DMCFREQ
    stx APUSTATUS
    bit PPUSTATUS
@warm1:
    bit PPUSTATUS
    bpl @warm1
    txa
@clear:
    sta $00,x
    sta $0100,x
    inx
    bne @clear
@warm2:
    bit PPUSTATUS
    bpl @warm2

    ppu_addr $3F00
@palette:
    lda palette,x               ; X = 0 here
    sta PPUDATA
    inx
    cpx #32
    bne @palette

    ppu_addr $0000              ; letters and stones
    lda #<common
    sta ptr
    lda #>common
    sta ptr+1
    ldx #COMMON
    jsr copy_tiles

draw:                           ; the picture is off here
    lda #0
    sta next
    ldx #31
@attr:
    sta attr,x
    dex
    bpl @attr
    ppu_addr $2000
    tay                         ; A = 0: 1024 bytes, attributes too
    ldx #4
@wipe:
    sta PPUDATA
    iny
    bne @wipe
    dex
    bne @wipe

    sta who                     ; A = 0
    lda hero
    jsr figure
    inc who
    lda foe
    clc
    adc #HEROES
    jsr figure

    ldx next                    ; the other sprites: below the screen
    lda #$FF
@hide:
    sta oam,x
    inx
    bne @hide

    ppu_addr $2000 + FLOOR * 32
    ldx #32
@floor:
    txa
    lsr
    lsr
    eor identity,x              ; no pattern to the eye
    and #1
    ora #STONE & $FE
    .assert STONE .mod 2 = 0, error
    sta PPUDATA
    dex
    bne @floor

    ppu_addr $2000 + 25 * 32 + 2
@hint:
    lda hint,x                  ; X = 0 here
    sta PPUDATA
    inx
    cpx #HINT_LENGTH
    bne @hint

    ppu_addr $23C8              ; palettes of rows 4-19
    ldx #0
@colours:
    lda attr,x
    sta PPUDATA
    inx
    cpx #32
    bne @colours
    lda #$AA                    ; and grey below
@grey:
    sta PPUDATA
    inx
    cpx #56
    bne @grey

    lda frame                   ; on again in vblank, with the sprites in place
    ldx #CTRL_ON
    bit PPUSTATUS
    stx PPUCTRL
@wait:
    cmp frame
    beq @wait
    lda #MASK_ON
    sta PPUMASK

loop:
    lda frame
@frame:
    cmp frame
    beq @frame
    jsr read_pad
    lda pressed
    lsr
    bcs @right
    lsr
    bcs @left
    lsr
    bcs @down
    lsr
    bcc loop
    dec foe
    bpl @change
    lda #FOES - 1
    sta foe
    bpl @change
@down:
    ldx foe
    inx
    cpx #FOES
    bne :+
    ldx #0
:   stx foe
    jmp @change
@left:
    dec hero
    bpl @change
    lda #HEROES - 1
    sta hero
    bpl @change
@right:
    ldx hero
    inx
    cpx #HEROES
    bne :+
    ldx #0
:   stx hero
@change:
    lda frame                   ; off in vblank
@off:
    cmp frame
    beq @off
    lda #0
    sta PPUMASK
    sta PPUCTRL
    jmp draw

; A = which. Reads its data once from front to back; ptr always stands at the next part.
figure:
    asl
    tax
    lda figures,x
    sta ptr
    lda figures+1,x
    sta ptr+1
    ldy #6
@size:
    lda (ptr),y
    sta size,y
    dey
    bpl @size
    lda #7
    jsr skip

    lda #>($2000 + 23 * 32)     ; name
    sta PPUADDR
    ldx who
    lda name_at,x
    sta PPUADDR
    ldx #10
    jsr copy

    ldy #31                     ; palettes; the two never share a byte
@attr:
    lda (ptr),y
    ora attr,y
    sta attr,y
    dey
    bpl @attr
    lda #32
    jsr skip

@row:                           ; tile numbers
    lda where
    sta PPUADDR
    lda where+1
    sta PPUADDR
    clc
    adc #32
    sta where+1
    bcc :+
    inc where
:   ldx wide
    jsr copy
    dec high
    bne @row

    ldy #0
    ldx next
@sprite:
    lda (ptr),y
    sta oam,x
    inx
    iny
    cpy sprites
    bne @sprite
    stx next
    tya
    jsr skip

    ldx who
    lda tile_hi,x
    sta PPUADDR
    lda tile_lo,x
    sta PPUADDR
    ldx tiles
    jsr copy_tiles
    ldx who
    lda pattern_hi,x
    sta PPUADDR
    lda pattern_lo,x
    sta PPUADDR
    ldx patterns
copy_tiles:                     ; X tiles from ptr
    stx count
:   ldx #16
    jsr copy
    dec count
    bne :-
    rts

copy:                           ; X bytes from ptr
    ldy #0
:   lda (ptr),y
    sta PPUDATA
    iny
    dex
    bne :-
    tya
skip:                           ; ptr += A
    clc
    adc ptr
    sta ptr
    bcc :+
    inc ptr+1
:   rts

read_pad:
    lda pad
    pha
    lda #1
    sta pad                     ; the 1 falls out after eight buttons
    sta JOY1
    lsr
    sta JOY1
:   lda JOY1
    lsr
    rol pad
    bcc :-
    pla
    eor #$FF
    and pad
    sta pressed
    rts

nmi:
    pha
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    inc frame
    pla
irq:
    rti

.segment "RODATA"
name_at:    .byte <($2000 + 23 * 32 + 2), <($2000 + 23 * 32 + 20)
tile_hi:    .byte >(HERO_TILE * 16), >(FOE_TILE * 16)
tile_lo:    .byte <(HERO_TILE * 16), <(FOE_TILE * 16)
pattern_hi: .byte $10, >($1000 + FOE_SPRITE * 16)
pattern_lo: .byte $00, <($1000 + FOE_SPRITE * 16)
identity:   .repeat 33, i
            .byte (i * 5) >> 1
            .endrepeat

.segment "VECTORS"
    .addr nmi, reset, irq
