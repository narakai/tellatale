; The upper half of the screen: a backdrop, the hero, and who or what stands across from him.
;
; A picture is made only between two turns of the network, in the memory that is the network's
; at other times: every turn starts with an empty head. The new screen is put together there,
; the old one fades out, everything goes to the PPU while the picture is off, and it fades in.
; The sprites are sent once, too: the PPU keeps them as long as the picture is on.
;
; The pictures themselves are in banks of their own: see pictures.py.

.include "nes.inc"
.include "names.inc"
.include "pictures.inc"
.include "net_banks.inc"

.export show, stage, across, alone, label_at
.export dark, light, fade_in, heroes_in, hero_swap, boot_pictures, title_in, off
.export fade, fade_req, swap_req, tint, flash, glyphs, palettes
.export MAP, ATTR
.import banks, wait_frames, place_title_lo, place_title_hi
.importzp frame, ptr

OAMADDR = $2003
OAMDMA  = $4014
NONE    = $FF

; ---- the network's memory, borrowed
OAM     = $0200
MAP     = $0300                 ; rows 2-16
ATTR    = MAP + 480             ; palettes of rows 0-15
.assert ATTR + 32 = $0500, error
at      = $00                   ; two bytes: where we read
to      = $02                   ; two bytes: where in MAP
wide    = $04                   ; the head of a figure, in its order
high    = $05
tiles   = $06
patterns = $07
sprites = $08
column  = $09
tile    = $0A                   ; the next free tile, and the next free one for sprites
pattern = $0B
next    = $0C                   ; free byte in OAM
count   = $0D
left    = $0E
sending = $0F                   ; nonzero: tiles go to the PPU, too
blocks  = $10                   ; row of 16 x 16
bits    = $11
above   = $12                   ; the line over its first sprite line
before  = $13                   ; the tile before its first one
hero_tile    = $18              ; while you choose who you are, all four are there
hero_pattern = $1C

CTRL_ON = %10001000             ; as in screen.s
MASK_ON = %00011110

.bss
stage:    .res 1                ; what is to be seen: the backdrop
alone:    .res 1                ; the hero, or NONE
across:   .res 1                ; the other one, or NONE
label_at: .res 1                ; the line at the top right (a place), or NONE
shown:    .res 4                ; and what is seen now
fade:     .res 1                ; 0: all colours, 4: black
fade_req: .res 1                ; nonzero: the NMI writes the palettes, then zeroes it
swap_req: .res 1                ; the same for the hero in the middle
tint:     .res 1                ; 16: the storyteller's colours
flash:    .res 1                ; frames of red
off:      .res 1                ; nonzero: the picture is off, and the NMI keeps away from the PPU
.assert alone = stage + 1 && across = stage + 2 && label_at = stage + 3, error

.code
; ---------------------------------------------------------------- scenes
; Show what `stage`, `alone`, `across` and `label_at` say, if it is not there already.
show:
    ldx #3
:   lda stage,x
    cmp shown,x
    bne @new
    dex
    bpl :-
    rts
@new:
    jsr dark
    ldx #3
:   lda stage,x
    sta shown,x
    dex
    bpl :-
    jsr clean
    lda stage
    jsr backdrop
    lda #HERO_AT
    ldx across
    bpl :+
    lda #ALONE_AT               ; nobody else: he has the middle
:   sta column
    ldx alone
    bmi :+
    jsr hero_figure
:   lda #NONE
    sta column
    lda across
    bmi :+
    jsr figure
:   ldx #0
    lda across
    cmp #PIC_TELLER
    bne :+
    ldx #16
:   stx tint
    jsr title
    jsr light
    ; fall through

fade_in:
    lda fade
    beq @done
    dec fade
    jsr fade_step
    jmp fade_in
@done:
    rts

; Fade out, then the picture is off and the PPU ours.
dark:
    lda fade
    cmp #4
    beq @off
    inc fade
    jsr fade_step
    jmp dark
@off:
    lda frame
:   cmp frame
    beq :-
    lda #0
    sta PPUMASK
    inc off
    rts

fade_step:
    inc fade_req
:   lda fade_req
    bne :-
    lda #2
    jmp wait_frames

; Map, palettes and sprites to the PPU; then the picture is on, still black.
light:
    ppu_addr $2000 + 2 * 32
    ldx #0
:   lda MAP,x
    sta PPUDATA
    inx
    bne :-
:   lda MAP+256,x
    sta PPUDATA
    inx
    cpx #<480
    bne :-
    ppu_addr $23C0
    ldx #0
:   lda ATTR,x
    sta PPUDATA
    inx
    cpx #32
    bne :-
shine:                          ; the picture is on in the next vblank
    lda frame
:   cmp frame
    beq :-
    bit PPUSTATUS
    lda #0
    sta OAMADDR
    lda #>OAM
    sta OAMDMA
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda #MASK_ON
    sta PPUMASK
    lda #CTRL_ON
    sta PPUCTRL
    lda #0
    sta off
    rts

; Nothing yet: no sprites, and the first tile that is not everybody's.
clean:
    ldx #0
    stx next
    stx pattern
    lda #NONE
:   sta OAM,x
    inx
    bne :-
    lda #COMMON
    sta tile
    sta sending
    rts

; The place: top right, or in the middle when there is nothing else.
title:
    ldx label_at
    bmi @none
    lda place_title_lo,x
    sta at
    lda place_title_hi,x
    sta at+1
    ldy #$FF
:   iny
    lda (at),y
    bne :-
    sty count
    lda stage
    cmp #PIC_BACK_NOTHING
    beq @middle
    lda #29                     ; one after the last letter
    sec
    sbc count
    ldy #>MAP
    bne @write                  ; always
@middle:
    lda count
    lsr
    eor #$FF
    sec
    adc #<(6 * 32 + 16)
    ldy #>MAP
@write:
    sta to
    sty to+1
    ldy #0
:   lda (at),y
    beq @none
    tax
    lda glyphs - ' ',x
    sta (to),y
    iny
    bne :-                      ; always
@none:
    rts

; ---------------------------------------------------------------- who are you?
; The picture is off. All four heroes, with everything they need; then the first one.
heroes_in:
    lda #NONE                   ; whatever was there is gone
    sta shown
    lda #0
    sta tint
    jsr clean
    lda #PIC_BACK_TOP
    jsr backdrop
    ldx #0
@hero:
    stx left
    lda tile
    sta hero_tile,x
    lda pattern
    sta hero_pattern,x
    lda #0
    sta next
    lda #ALONE_AT
    sta column
    txa
    pha
    jsr hero_figure
    pla
    tax
    inx
    cpx #HEROES
    bne @hero
    ldx #0
    ; fall through

; X = hero: put him together in memory.
one_hero:
    txa
    pha
    jsr clean
    lda #0
    sta sending
    lda #PIC_BACK_TOP
    jsr backdrop
    lda #ALONE_AT
    sta column
    pla
    tax
    lda hero_tile,x
    sta tile
    lda hero_pattern,x
    sta pattern
hero_figure:                    ; X = hero
    txa
    clc
    adc #PIC_FIGHTER
    jmp figure

; X = hero: he takes the place of the one who is there, between two pictures.
hero_swap:
    jsr one_hero
    inc swap_req
:   lda swap_req
    bne :-
    rts

; ---------------------------------------------------------------- reading a picture
; A = picture: its bank, and `at` on its first byte.
open:
    tax
    lda picture_lo,x
    sta at
    lda picture_hi,x
    sta at+1
    lda picture_bank,x
    clc
    adc #NET_BANKS
    tay
    sta banks,y
    rts

backdrop:
    jsr open
    ldy #0
    lda (at),y
    sta tiles
    lda #1
    jsr skip
    ldy #0
:   lda (at),y
    sta MAP,y
    iny
    bne :-
    inc at+1
:   lda (at),y
    sta MAP+256,y
    iny
    bne :-
    inc at+1
    ; fall through

; Tiles for the background, from `at`.
background:
    lda sending
    beq @next
    lda tile
    ldy #0
    jsr address
    ldx tiles
    jsr copy
@next:
    lda tile
    clc
    adc tiles
    sta tile
    rts

; A = tile, Y = 0, or $10 for sprites.
address:
    sty count
    pha
    lsr
    lsr
    lsr
    lsr
    ora count
    sta PPUADDR
    pla
    asl
    asl
    asl
    asl
    sta PPUADDR
    rts

copy:                           ; X tiles from `at`
    beq @done
@tile:
    ldy #0
:   lda (at),y
    sta PPUDATA
    iny
    cpy #16
    bne :-
    tya
    jsr skip
    dex
    bne @tile
@done:
    rts

skip:                           ; at += A
    clc
    adc at
    sta at
    bcc :+
    inc at+1
:   rts

; A = picture, `column` = where, or NONE: where it belongs. Its feet are on the floor.
figure:
    jsr open
    lda column
    pha
    ldy #5
:   lda (at),y
    sta wide,y
    dey
    bpl :-
    pla
    bmi :+
    sta column
:   lda #6
    jsr skip

    lda #14                     ; its first row in MAP
    sec
    sbc high
    sta left
    lsr
    sta blocks
    inc blocks                  ; MAP begins on the second row of 16 x 16
    lda left
    asl
    asl
    asl
    adc #15                     ; carry is clear
    sta above
    ldx tile
    dex
    stx before
    lda left
    lsr
    lsr
    lsr
    clc
    adc #>MAP
    sta to+1
    lda left
    asl
    asl
    asl
    asl
    asl
    ora column
    sta to
    lda high
    sta count
@row:
    ldy #0
@name:
    lda (at),y
    beq @put
    cmp #NONE
    beq @keep                   ; nothing here: the backdrop
    clc
    adc before
@put:
    sta (to),y
@keep:
    iny
    cpy wide
    bne @name
    tya
    jsr skip
    lda to
    clc
    adc #32
    sta to
    bcc :+
    inc to+1
:   dec count
    bne @row

    lsr high                    ; palettes: one for each 16 x 16
@band:
    lda column
    lsr
    sta left
    ldy #0
@block:
    lda (at),y
    bmi @same
    sta bits
    lda blocks                  ; which byte, and which two bits of it
    lsr
    lda left
    and #1
    bcc :+
    ora #2
:   tax
    lda blocks
    lsr
    asl
    asl
    asl
    asl
    ora left
    lsr
    pha
    lda bits
    cpx #0
    beq @shifted
:   asl
    asl
    dex
    bne :-
@shifted:
    sta bits
    lda blocks
    lsr
    lda left
    and #1
    bcc :+
    ora #2
:   tax
    lda others,x
    sta count
    pla
    tax
    lda ATTR,x
    and count
    ora bits
    sta ATTR,x
@same:
    inc left
    iny
    tya
    asl
    cmp wide
    bne @block
    tya
    jsr skip
    inc blocks
    dec high
    bne @band

    ldy #0                      ; sprites: y, tile, palette, x from its corner
    ldx next
    lda sprites
    beq @tiles
@sprite:
    lda (at),y
    clc
    adc above
    sta OAM,x
    iny
    lda (at),y
    clc
    adc pattern
    sta OAM+1,x
    iny
    lda (at),y
    sta OAM+2,x
    iny
    lda column
    asl
    asl
    asl
    clc
    adc (at),y
    sta OAM+3,x
    iny
    inx
    inx
    inx
    inx
    cpy sprites
    bne @sprite
    stx next
    tya
    jsr skip
@tiles:
    jsr background
    lda sending
    beq :+
    lda pattern
    ldy #$10
    jsr address
    ldx patterns
    jsr copy
:   lda pattern
    clc
    adc patterns
    sta pattern
    rts

; ---------------------------------------------------------------- the title, and what comes after it
; A whole screen with tiles of its own; still black.
title_in:
    jsr dark
    lda #PIC_TITLE
    jsr open
    ldy #0
    sty tint
    lda (at),y
    sta tiles
    iny
    lda (at),y
    sta patterns
    lda #2
    jsr skip
    ppu_addr $0000
    ldx tiles
    jsr copy
    ppu_addr $2000
    ldx #1024 / 16
    jsr copy
    ppu_addr $1000
    ldx patterns
    jsr copy
    ldy #0
:   lda (at),y
    sta OAM,y
    iny
    bne :-
    jmp shine

; Letters, box and hearts, for all the rest; the picture is off.
boot_pictures:
    lda #PIC_BOOT
    jsr open
    ldy #0
    lda (at),y
    pha
    lda #1
    jsr skip
    lda #0
    sta PPUADDR
    sta PPUADDR
    pla
    tax
    jsr copy
    ppu_addr $2000
    ldx #1024 / 16
    jsr copy
    lda #NONE
    sta shown
    rts

.rodata
others: .byte %11111100, %11110011, %11001111, %00111111
.include "picture_tables.inc"
.segment "NET"
    .incbin "pictures.bin"
