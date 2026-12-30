; In the network's place, for test_rules.py: says any name he can think of and picks anything.
; So a whole game takes seconds, and all the rules and cards can be tried.

.include "net.inc"

.export feed, think, speak, spoken, ballot, vote_for, vote, listen, random, known, knows

.bss
known:  .res 24
knows:  .res 1
may:    .res SYMBOLS
letter: .res 1
top:    .res 1

.code
listen:
    rts
feed:
    rts
think:
    lda #0
    sta letter
    rts
; A space where none can be, a letter for a name, a full stop, the end.
speak:
    ldy letter
    inc letter
    ldx line,y
    cpy #1
    bne spoken
:   jsr random
    and #31
    cmp #KINDS
    bcs :-
    tay
    ldx kinds,y
spoken:
    cpx #0
    rts
ballot:
    lda #0
    ldx #SYMBOLS - 1
:   sta may,x
    dex
    bpl :-
    rts
vote_for:
    inc may,x
    rts
; The highest number wins; the first of two that are equal.
vote:
    ldy #0                      ; nobody yet
    ldx #0
@one:
    lda may,x
    beq @next
    jsr random
    cpy #0
    beq @take
    cmp top
    bcc @next
    beq @next
@take:
    sta top
    txa
    tay
@next:
    inx
    cpx #SYMBOLS
    bne @one
    tya
    tax
    rts
random:
    RANDOM
    rts
.rodata
line:   .byte 1, 0, 29, 0
kinds:  .byte 24, 21, 9, 14, 20, 17, 10, 8, 13, 3, 19       ; the letters of BLANKS, rpg/tale.py
KINDS = * - kinds
.segment "TABLES"
    .res $500
