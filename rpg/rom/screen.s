; The screen, the pad and his voice, as in src/main.s.
;
; The NMI owns the screen. Everything else only leaves letters in the queue (putc) or a whole
; row in row_buf, so the network has the rest of the machine.
;
; Below, the box: four lines that he fills letter by letter, or a menu. Above it, the picture:
; see scene.s.

.include "nes.inc"
.include "names.inc"
.include "pictures.inc"

.export putc, wait_page, clear_text, row_start, row_show, wait_frames
.export row_buf, row_len, thinking, banks
.exportzp pressed, frame, ptr, waiting
.import tale
.import sound_on, sound_tick, music_switch, at_hi, off
.import fade, fade_req, swap_req, tint, flash, glyphs, palettes, MAP, ATTR

NEWLINE    = $0A
QUEUE_SIZE = 32                 ; power of two
BANK_COUNT = 32

.ifdef FAST                     ; for test_rules.py
CHAR_DELAY  = 0
COMMA_DELAY = 0
STOP_DELAY  = 0
.else
CHAR_DELAY  = 3                 ; frames between letters
COMMA_DELAY = 12
STOP_DELAY  = 20                ; . ! ?
.endif

; His voice: a thin 25% wave at volume 6 of 15, see sound.s
VOICE_HI    = 5 << 3 | 2        ; 1/30 s, then the chip stops it; 146-218 Hz

REPEAT_FIRST = 18               ; frames before a held direction repeats
REPEAT_NEXT  = 7

CTRL_ON    = %10001000          ; NMI on, background from $0000, sprites from $1000
MASK_ON    = %00011110          ; everything on, left column shown
RED        = %00100000          ; you are hurt

.segment "HEADER"               ; NES 2.0, mapper 30, 512 KB, 32 KB CHR-RAM, bus conflicts
    .byte "NES", $1A, 32, 0, $E1, $18, 0, 0, 0, 9, 0, 0, 0, 0

.zeropage
frame:     .res 1
q_head:    .res 1               ; written by putc only
q_tail:    .res 1               ; written by NMI only
cursor:    .res 2               ; VRAM address, low byte first
clear_req: .res 1               ; nonzero: NMI wipes the box, then zeroes it
waiting:   .res 1               ; nonzero: blink the page arrow
pad:       .res 1               ; buttons held: A B Select Start Up Down Left Right
pressed:   .res 1               ; buttons newly pressed; whoever acts on them clears it
pad_new:   .res 1               ; NMI only
ptr:       .res 2               ; main loop only

.segment "QUEUE"
queue:     .res QUEUE_SIZE

.bss
row_buf:   .res ROW_COLS        ; a row for the NMI to draw at once
row_at:    .res 2               ; where, low byte first
row_len:   .res 1               ; how much of it
row_req:   .res 1               ; nonzero: draw it, then zero this
delay:     .res 1               ; both NMI only
line:      .res 1
level:     .res 1               ; NMI only
thinking:  .res 1               ; nonzero: dots come and go
repeat:    .res 1               ; frames until a held direction counts again

.code
; ---------------------------------------------------------------- boot
reset:
    sei
    cld
    ldx #$40
    stx JOY2                    ; no APU frame IRQ
    ldx #$FF
    txs
    inx                         ; X = 0
    stx PPUCTRL
    stx PPUMASK
    stx DMCFREQ
    stx APUSTATUS
    stx banks                   ; the mapper latch is random at power-on: PRG 0, CHR 0

    bit PPUSTATUS
@warm1:
    bit PPUSTATUS
    bpl @warm1
    txa
@clear:
    sta $00,x
    sta $0100,x
    sta $0200,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne @clear
@warm2:
    bit PPUSTATUS
    bpl @warm2

    ppu_addr $3F00
    ldx #32
    lda #$0F
@black:
    sta PPUDATA
    dex
    bne @black
    lda #4
    sta fade                    ; all is dark
    jsr sound_on

    inc clear_req               ; first NMI homes the cursor
    bit PPUSTATUS
    lda #CTRL_ON                ; the picture itself: see scene.s
    sta PPUCTRL
again:
    jsr tale
    jmp again

; ---------------------------------------------------------------- for everybody
; A = character. Blocks only while the queue is full. Clobbers X.
putc:
    ldx q_head
    sta queue,x                 ; the slot at q_head is always free
    inx
    txa
    and #QUEUE_SIZE - 1
@full:
    cmp q_tail
    beq @full
    sta q_head                  ; publish
    rts

; Let the text finish, wait for a button, clear the box.
wait_page:
    lda q_head
@drain:
    cmp q_tail
    bne @drain
    lda #0
    sta pressed
    inc waiting
@press:
    lda pressed
    and #BTN_A | BTN_B | BTN_START
    beq @press
    lda #0
    sta pressed
    sta waiting
    ; fall through

clear_text:
    jsr row_free                ; a row still to be drawn would come after the wipe
    inc clear_req
:   lda clear_req
    bne :-
    rts

row_free:
    lda row_req
    bne row_free
    rts

; Wait until row_buf is free, then blank it. Preserves X.
row_start:
    jsr row_free
    ldy #ROW_COLS - 1
    lda #' '
:   sta row_buf,y
    dey
    bpl :-
    lda #ROW_COLS
    sta row_len
    rts

; Put row_buf at VRAM address Y:A (high, low). Preserves X.
row_show:
    sta row_at
    sty row_at+1
    inc row_req
    rts

; A = how many frames. Clobbers A only.
wait_frames:
.ifdef FAST
    rts
.endif
    clc
    adc frame
:   cmp frame
    bne :-
    rts

; ---------------------------------------------------------------- NMI
nmi:
    pha
    txa
    pha
    tya
    pha
    inc frame

    lda off                     ; a new picture is on its way to the PPU
    beq @screen
    jmp @pads
@screen:
    lda clear_req
    beq :+
    jsr clear_box
    jmp @animate
:   lda row_req
    beq @type
    jsr draw_row
    jmp @animate

@type:
    lda fade_req
    beq :+
    jsr draw_palettes
    jmp @done
:   lda swap_req
    beq :+
    jsr draw_hero
    jmp @done
:
    lda delay
    beq @ready
    dec delay
    bit pad                     ; holding A skips the delay
    bpl @animate
@ready:
    ldx q_tail
    cpx q_head
    beq @animate                ; nothing to say yet
    ldy queue,x
    cpy #NEWLINE
    beq @newline
    lda cursor+1
    sta PPUADDR
    lda cursor
    sta PPUADDR
    lda glyphs - ' ',y
    sta PPUDATA
    inc cursor                  ; a line never crosses a page
    cpy #'A'
    bcc :+
    lda at_hi                   ; a sound has the pulse
    bne :+
    tya                         ; each letter has its own pitch, one of eight
    asl
    asl
    asl
    asl
    asl
    sta PULSE_LO
    lda #VOICE_HI
    sta PULSE_HI
:
    lda #CHAR_DELAY
    cpy #','
    beq @comma
    cpy #'.'
    beq @stop
    cpy #'!'
    beq @stop
    cpy #'?'
    bne @pause
@stop:
    lda #STOP_DELAY
    bne @pause
@comma:
    lda #COMMA_DELAY
@pause:
    sta delay
@pop:
    inx
    txa
    and #QUEUE_SIZE - 1
    sta q_tail
    jmp @animate
@newline:
    ldy line
    iny
    sty line
    lda line_lo,y
    sta cursor
    lda line_hi,y
    sta cursor+1
    jmp @pop

@animate:
    lda frame
    and #7
    bne @done
    jsr animate
@done:
    lda flash
    beq :+
    dec flash
    beq @calm
    lda #MASK_ON | RED
    bne @mask                   ; always
@calm:
    lda #MASK_ON
@mask:
    sta PPUMASK
:   lda #0                      ; PPUADDR writes moved the scroll: put it back
    sta PPUSCROLL
    sta PPUSCROLL
    lda #CTRL_ON
    sta PPUCTRL

@pads:
    ldx #1
    stx JOY1
    stx pad_new                 ; its 1 falls out after eight buttons
    dex
    stx JOY1
@button:
    lda JOY1
    and #%11                    ; bit 1: Famicom expansion port
    cmp #1
    rol pad_new
    bcc @button
    lda pad
    eor #$FF
    and pad_new                 ; down now, up before
    bne @fresh
    lda pad_new
    and #BTN_UP | BTN_DOWN
    beq @held
    dec repeat
    bne @held
    ldy #REPEAT_NEXT
    bne @count                  ; always
@fresh:
    ldy #REPEAT_FIRST
@count:
    sty repeat
    ora pressed
    sta pressed
@held:
    lda pad_new
    sta pad
    lda pressed
    and #BTN_SELECT
    beq :+
    eor pressed
    sta pressed
    jsr music_switch
:   jsr sound_tick

    pla
    tay
    pla
    tax
    pla
irq:
    rti

; row_buf to row_at: about 550 cycles.
draw_row:
    lda row_at+1
    sta PPUADDR
    lda row_at
    sta PPUADDR
    ldx #0
    stx row_req
:   ldy row_buf,x
    lda glyphs - ' ',y
    sta PPUDATA
    inx
    cpx row_len
    bne :-
    rts

; All colours, `fade` steps darker: about 900 cycles.
draw_palettes:
    ppu_addr $3F00
    sta fade_req                ; A = 0
    ldx tint                    ; the background's, then the sprites'
    ldy #16
    jsr @some
    ldx #0
    ldy #16
@some:
    lda fade
    asl
    asl
    asl
    asl
    sta level
:   lda palettes,x
    sec
    sbc level
    bcs :+
    lda #$0F
:   sta PPUDATA
    inx
    dey
    bne :--
    rts

; The hero in the middle: rows 8-15 of MAP, his palettes and sprites. About 1450 cycles.
HERO_MAP = MAP + 6 * 32 + ALONE_AT
draw_hero:
    lda #0
    sta swap_req
    sta $2003
    lda #$02
    sta $4014
    ldx #0
@row:
    lda #$21
    sta PPUADDR
    txa
    clc
    adc #ALONE_AT
    sta PPUADDR
    .repeat 6, i
    lda HERO_MAP+i,x
    sta PPUDATA
    .endrepeat
    txa
    clc
    adc #32
    tax
    bne @row
    .repeat 2, i
    ppu_addr $23D3 + i * 8
    lda ATTR + 19 + i * 8
    sta PPUDATA
    lda ATTR + 20 + i * 8
    sta PPUDATA
    .endrepeat
    rts

clear_box:
    ldy #3
@row:
    lda line_hi,y
    sta PPUADDR
    ldx line_lo,y
    dex                         ; the menu's cursor stands left of the text
    stx PPUADDR
    lda #0
    ldx #ROW_COLS / 2
:   sta PPUDATA
    sta PPUDATA
    dex
    bne :-
    dey
    bpl @row
    ppu_addr DOTS_AT
    lda #0
    sta PPUDATA
    sta PPUDATA
    sta PPUDATA
    lda #<(ROW0 + 1)
    sta cursor
    lda #>(ROW0 + 1)
    sta cursor+1
    lda #0
    sta line
    sta delay
    sta clear_req
    rts

; Every 8 frames: the arrow while he waits, one to three dots while he thinks.
animate:
    lda waiting
    beq @think
    ppu_addr DOTS_AT + 2
    lda frame
    and #16
    beq :+
    lda glyphs + ARROW - ' '
:   sta PPUDATA                 ; blank or arrow
    rts
@think:
    lda thinking
    beq @done
    ppu_addr DOTS_AT
    lda frame
    lsr
    lsr
    lsr
    lsr
    and #3
    tax
    ldy #3
@dot:
    lda #0
    dex
    bmi :+
    lda glyphs + '.' - ' '
:   sta PPUDATA
    dey
    bne @dot
@done:
    rts

; ---------------------------------------------------------------- data
.rodata
banks:                          ; write bank N over the byte that already holds N
    .repeat BANK_COUNT, i
    .byte i
    .endrepeat

line_lo: .byte <(ROW0 + 1), <(ROW1 + 1), <(ROW2 + 1), <(ROW3 + 1)
line_hi: .byte >(ROW0 + 1), >(ROW1 + 1), >(ROW2 + 1), >(ROW3 + 1)

.segment "NET"
    .incbin "net.bin"
.segment "VECTORS"
    .addr nmi, reset, irq
