; A ROM without a screen: turns of real games from `tape`, as fast as they go.
; test_net.py writes the tape, watches from outside and compares with rpg/play.py.

.include "net.inc"

.import feed, think, speak, ballot, vote_for, vote, listen, known, knows
.export banks, tape, finished

TELL   = $FC                    ; how many cards, then their numbers; then the letters he hears
VOTE   = $FD                    ; how many letters, then they
REPLY  = $FE
FINISH = $FF
LONGEST = 110

.segment "HEADER"               ; NES 2.0, mapper 30, 512 KB, 32 KB CHR-RAM
    .byte "NES", $1A, 32, 0, $E1, $18, 0, 0, 0, 9, 0, 0, 0, 0
.zeropage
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
    sta $0500,x
    sta $0600,x
    inx
    bne :-
    lda #>tape
    sta at+1
    lda #<tape
    sta at
next:
    jsr read
    tax
    cpx #FINISH
    beq finished
    cpx #REPLY
    beq reply
    cpx #VOTE
    beq choice
    cpx #TELL
    beq story
    jsr feed
    jmp next
finished:
    jmp finished
story:
    jsr read
    sta knows
    ldx #0
:   jsr read
    sta known,x
    inx
    cpx knows
    bne :-
    jsr listen
    jmp next
reply:
    jsr think
    lda #LONGEST
    sta left
:   jsr speak
    beq next
    jsr feed
    dec left
    bne :-
    beq next                    ; always
choice:
    jsr think
    jsr ballot
    jsr read
    sta left
:   jsr read
    tax
    jsr vote_for
    dec left
    bne :-
    jsr vote
    jmp next
read:                           ; keeps X
    ldy #0
    lda (at),y
    inc at
    bne :+
    inc at+1
:   rts
irq:
    rti
.rodata
banks:                          ; write bank N over the byte that already holds N
    .repeat 32, i
    .byte i
    .endrepeat
tape: .res 8192, FINISH
.segment "NET"
    .incbin "net.bin"
.segment "VECTORS"
    .addr irq, reset, irq
