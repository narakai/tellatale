; The old man: boot, draw the dungeon, say hello, hand over to talk.s.
;
; The NMI owns the screen and the pad. Everything else only leaves letters in the queue
; (putc) or a whole line in row_buf, so the network has the rest of the machine.
;
; RAM: $F0-$FF here | $100-$11F queue | $1D0-$1FF stack | $600-$68F talk.s and here | the rest: net.inc
; No sprites, so no OAM buffer (256 bytes) and no DMA (513 cycles a frame).

.include "nes.inc"
.include "net.inc"
.include "assets.inc"

.export putc, stir, clear_text, wait_page, row_buf, row_line, row_req, thinking
.exportzp pressed, frame, ptr
.import banks, count_weights, talk, random

NEWLINE    = $0A
BLANK      = ' '
ARROW      = $7F
QUEUE_SIZE = 32                 ; power of two

CHAR_DELAY  = 3                 ; frames between letters
COMMA_DELAY = 12
STOP_DELAY  = 20                ; . ! ?

; His voice: a blip for every letter, none for spaces and stops.
VOICE_VOL   = %01010110         ; a thin 25% wave at volume 6 of 15
VOICE_HI    = 5 << 3 | 2        ; 1/30 s, then the chip stops it; 146-218 Hz

REPEAT_FIRST = 18               ; frames before a held direction repeats
REPEAT_NEXT  = 5

CTRL_ON    = %10000000          ; NMI on, patterns and nametable 0
MASK_ON    = %00001010          ; background on, left column shown, no sprites

.segment "HEADER"               ; NES 2.0
    .byte "NES", $1A
    .byte 32, 0                 ; 512 KB PRG, no CHR-ROM
    .byte $E1, $18              ; mapper 30, vertical mirroring
    .byte 0, 0, 0               ; submapper 0 without battery: bus conflicts
    .byte 9                     ; 32 KB CHR-RAM
    .byte 0, 0, 0, 0

.zeropage
frame:     .res 1
q_head:    .res 1               ; written by putc only
q_tail:    .res 1               ; written by NMI only
delay:     .res 1
line:      .res 1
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
row_buf:   .res TEXT_COLS       ; a line for the NMI to draw at once
row_line:  .res 1               ; where: 0-3
row_req:   .res 1               ; nonzero: draw it, then zero this
thinking:  .res 1               ; nonzero: he keeps his eyes shut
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
@palette:
    lda palette,x               ; X = 0 here
    sta PPUDATA
    inx
    cpx #16
    bne @palette

    jsr load_font
    ppu_addr $0800              ; tile $80
    lda #<art
    ldy #>art
    ldx #>(ART_TILES * 16 + 255)
    jsr copy_pages
    ppu_addr $2000
    lda #<screen
    ldy #>screen
    ldx #4
    jsr copy_pages

    lda #VOICE_VOL
    sta PULSE_VOL
    lda #%00001000              ; no pitch bend
    sta PULSE_BEND
    lda #1                      ; the first pulse channel is all he needs
    sta APUSTATUS

    inc clear_req               ; first NMI homes the cursor
    bit PPUSTATUS
@vblank:
    bit PPUSTATUS               ; turn on in vblank: no torn first frame
    bpl @vblank
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda #MASK_ON
    sta PPUMASK
    lda #CTRL_ON
    sta PPUCTRL

; ---------------------------------------------------------------- main loop
again:
    ldy #intro - messages
    jsr print
    jsr wait_page
    pha
    jsr stir
    pla
    and #BTN_SELECT             ; Select on the first page: he counts his stones
    beq :+
    ldy #counting - messages
    jsr print
    jsr count
    jsr wait_page
:   ldy #intro2 - messages
    jsr print
    jsr wait_page
    jsr stir
    ldy #intro3 - messages
    jsr print
    jsr wait_page
    jsr stir
    jsr talk
    ldy #outro - messages       ; he has forgotten you already
    jsr print
    jsr wait_page
    jmp again

count:
    jsr count_weights
    php
    ldy #msg_sum - messages
    jsr print
    lda sum+1
    jsr print_hex
    lda sum
    jsr print_hex
    ldy #msg_good - messages
    plp
    beq print
    ldy #msg_bad - messages
; Y = offset in messages, zero-terminated.
print:
    lda messages,y
    beq @done
    jsr putc
    iny
    bne print
@done:
    rts

print_hex:
    pha
    lsr a
    lsr a
    lsr a
    lsr a
    jsr @digit
    pla
    and #$0F
@digit:
    cmp #10
    bcc :+
    adc #'A' - '0' - 11         ; carry is set
:   adc #'0'                    ; carry is clear either way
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

; Let the text finish, wait for a button, clear the box. Returns the button in A.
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
    and #BTN_A | BTN_B | BTN_START | BTN_SELECT
    beq @press
    pha
    lda #0
    sta pressed
    sta waiting
    jsr clear_text
    pla
    rts

; Luck: nobody presses a button on the same frame twice. Never in the middle of a reply.
stir:
    lda frame
    eor rng+1
    sta rng+1
    jmp random                  ; spread it, or all presses land in the same byte

clear_text:
    inc clear_req
:   lda clear_req
    bne :-
    rts

; ---------------------------------------------------------------- upload helpers (rendering off)
; 1 bpp font -> 2 bpp tiles $20-$7F, ink in colour 1.
load_font:
    ppu_addr $0200
    lda #<font
    sta ptr
    lda #>font
    sta ptr+1
    ldx #96
@glyph:
    ldy #0
@ink:
    lda (ptr),y
    sta PPUDATA
    iny
    cpy #8
    bne @ink
    lda #0
@plane1:
    sta PPUDATA
    dey
    bne @plane1
    lda ptr
    clc
    adc #8
    sta ptr
    bcc :+
    inc ptr+1
:   dex
    bne @glyph
    rts

; A/Y = source low/high, X = number of 256-byte pages.
copy_pages:
    sta ptr
    sty ptr+1
    ldy #0
@byte:
    lda (ptr),y
    sta PPUDATA
    iny
    bne @byte
    inc ptr+1
    dex
    bne @byte
    rts

; ---------------------------------------------------------------- NMI
nmi:
    pha
    txa
    pha
    tya
    pha
    inc frame

    lda clear_req
    beq :+
    jsr clear_box
    jmp @animate
:   lda row_req
    beq @type
    jsr draw_line
    jmp @animate

@type:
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
    lda cursor
    and #31
    cmp #TEXT_END
    beq @wrap                   ; full line: break first, draw next frame
    lda cursor+1
    sta PPUADDR
    lda cursor
    sta PPUADDR
    sty PPUDATA
    inc cursor                  ; a line never crosses a page
    cpy #'A'
    bcc :+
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
    jsr next_line
    jmp @pop
@wrap:
    jsr next_line

@animate:
    lda frame
    and #7
    bne @done
    jsr animate
@done:
    lda #0                      ; PPUADDR writes moved the scroll: put it back
    sta PPUSCROLL
    sta PPUSCROLL
    lda #CTRL_ON
    sta PPUCTRL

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
    and #BTN_UP | BTN_DOWN | BTN_LEFT | BTN_RIGHT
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

    pla
    tay
    pla
    tax
    pla
irq:
    rti

; Preserves X. Past the last line, ask for a wipe instead.
next_line:
    ldy line
    iny
    cpy #4
    bcs @full
    sty line
    lda line_lo,y
    sta cursor
    lda line_hi,y
    sta cursor+1
    rts
@full:
    inc clear_req
    rts

; row_buf to line row_line: 380 cycles.
draw_line:
    ldy row_line
    lda line_hi,y
    sta PPUADDR
    lda line_lo,y
    sta PPUADDR
    ldx #0
    stx row_req
:   lda row_buf,x
    sta PPUDATA
    inx
    cpx #TEXT_COLS
    bne :-
    rts

clear_box:
    ldy #3
@row:
    lda line_hi,y
    sta PPUADDR
    lda line_lo,y
    sta PPUADDR
    lda #BLANK
    ldx #TEXT_COLS / 4
:   sta PPUDATA
    sta PPUDATA
    sta PPUDATA
    sta PPUDATA
    dex
    bne :-
    dey
    bpl @row
    ppu_addr ARROW_AT
    lda #BLANK
    sta PPUDATA
    lda #<LINE0
    sta cursor
    lda #>LINE0
    sta cursor+1
    lda #0
    sta line
    sta delay
    sta clear_req
    rts

; Every 8 frames; A = frame & 7 = 0 on entry. The torches flicker out of step.
animate:
    lda frame
    and #8
    lsr a                       ; 0 or 4: flame shape
    tax
    eor #4
    tay
    ppu_addr TORCH0_AT
    lda flames,x
    sta PPUDATA
    lda flames+1,x
    sta PPUDATA
    ppu_addr TORCH0_AT + 32
    lda flames+2,x
    sta PPUDATA
    lda flames+3,x
    sta PPUDATA
    ppu_addr TORCH1_AT
    lda flames,y
    sta PPUDATA
    lda flames+1,y
    sta PPUDATA
    ppu_addr TORCH1_AT + 32
    lda flames+2,y
    sta PPUDATA
    lda flames+3,y
    sta PPUDATA

    ldx #EYE_SHUT0              ; shut while he thinks, and for a blink every 256 frames
    ldy #EYE_SHUT1
    lda thinking
    bne @eyes
    lda frame
    beq @eyes
    ldx #EYE_OPEN0
    ldy #EYE_OPEN1
@eyes:
    ppu_addr EYE0_AT
    stx PPUDATA
    ppu_addr EYE1_AT
    sty PPUDATA

@arrow:
    lda waiting
    beq @done
    ppu_addr ARROW_AT
    lda frame
    and #16
    beq :+
    lda #ARROW - BLANK
:   ora #BLANK                  ; BLANK or ARROW
    sta PPUDATA
@done:
    rts

; ---------------------------------------------------------------- data
.rodata
palette: .byte $0F, $37, $17, $0F       ; text: parchment and bronze
         .byte $0F, $0C, $1C, $0F       ; stone
         .byte $0F, $03, $26, $30       ; hat, body, (white unused)
         .byte $0F, $07, $27, $38       ; fire

line_lo: .byte <LINE0, <LINE1, <LINE2, <LINE3
line_hi: .byte >LINE0, >LINE1, >LINE2, >LINE3

flames:  .byte FLAME_A0, FLAME_A1, FLAME_A2, FLAME_A3
         .byte FLAME_B0, FLAME_B1, FLAME_B2, FLAME_B3

font:    .incbin "font.bin"
art:     .incbin "art.chr"
screen:  .incbin "screen.nam"

messages:
msg_sum:  .byte NEWLINE, "Sum ", 0
msg_good: .byte ". All here.", 0
msg_bad:  .byte ". Thieves!", 0

          ;  123456789012345678901234
intro:    .byte "Ah. A visitor.", NEWLINE
          .byte "Or a very loud rat.", 0
intro2:   .byte "I have kept this dungeon", NEWLINE
          .byte "for three hundred years.", 0
intro3:   .byte "Ask me anything.", NEWLINE
          .byte "I know everything!", 0
counting: .byte "I count my stones", NEWLINE, "nightly", 0
outro:    .byte "...", NEWLINE, "What was I saying?", 0
.assert * - messages < 256, error, "messages are read with an 8-bit index"

.segment "VECTORS"
    .addr nmi, reset, irq
