; A ROM without a screen: feeds the symbols at `tape` to the network, as fast as it goes.
; tests/net.py writes the tape, watches from outside and compares with the reference.
.include "net.inc"
.include "nes.inc"
.import feed, think, pick, forget, listen, settle, known
.export banks, tape, finished
.exportzp pressed

TELL   = $FC                    ; five card numbers and the subject follow
FORGET = $FD
REPLY  = $FE                    ; think, then speak until a newline
FINISH = $FF

.segment "HEADER"
    .byte "NES", $1A, 32, 0, $E1, $18, 0, 0, 0, 9, 0, 0, 0, 0
.zeropage
pressed: .res 1
.bss
at:     .res 2
left:   .res 1
.code
reset:
    sei
    cld
    ldx #$FF
    txs
    inx
    txa
:   sta $00,x
    sta $0200,x
    sta $0600,x
    inx
    bne :-
    lda #>tape
    sta $F2
    lda #<tape
    sta $F1
next:
    jsr read
    tax
    cpx #FINISH
    beq finished
    cpx #REPLY
    beq reply
    cpx #FORGET
    beq over
    cpx #TELL
    beq story
    jsr feed
    jmp next
read:
    ldy #0
    lda ($F1),y
    inc $F1
    bne :+
    inc $F2
:   rts
story:
    ldx #0
:   jsr read
    sta known,x
    inx
    cpx #CARDS + 1
    bne :-
    jsr listen
    jsr settle
    jmp next
over:
    jsr forget
    jmp next
reply:
    jsr think
    lda #96
    sta left
:   jsr pick
    jsr feed
    lda sym
    beq :+
    dec left
    bne :-
:   jmp next
finished:
    jmp finished
irq:
    rti
.rodata
banks:
    .repeat 32, i
    .byte i
    .endrepeat
tape: .res 4096, FINISH
.segment "WEIGHTS"
    .incbin "weights.bin"
.segment "VECTORS"
    .addr irq, reset, irq
