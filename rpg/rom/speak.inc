; Choosing a letter. This runs in the SPEAK bank, where the word list is, too.
;
; Only letters that can lead to a word are looked at. Of these, the ones far behind the best are
; out; a little noise decides between the rest. For a vote (what comes next?) the caller says
; which letters stand for something, nobody is out, and there is more noise.

.include "margin.inc"

; NEW is free between two letters:
HABIT_AT  = NEW                 ; what tends to follow the last two letters
SCORE_LO  = NEW + 34
SCORE_HI  = NEW + 68
MAY       = NEW + 102           ; nonzero: this letter may come
LEAST     = NEW + 136           ; two bytes each
TOP       = NEW + 138
SUM       = NEW + 140

SPELL     = $0500               ; where we are in the word list; high byte 0: at the start of a line
VOTING    = $0502               ; nonzero: a vote
NOISE_WIDE = $C400

.macro RATE symbol              ; Y:A = score + $8000
    .local better, no
    sta SCORE_LO+symbol
    sty SCORE_HI+symbol
    cpy best+1
    bcc no
    bne better
    cmp best
    bcc no
better:
    sta best
    sty best+1
no:
.endmacro

.macro SPEAK_BEFORE
    .local clear, known, plain, way, scores
    lda #0
    sta best
    sta best+1
    lda VOTING
    bne scores
    ldx #SYMBOLS - 1            ; A = 0
clear:
    sta MAY,x
    dex
    bpl clear
    lda SPELL+1
    bne known
    lda #<WORD_START
    sta SPELL
    lda #>WORD_START
    sta SPELL+1
known:
    sta kp                      ; lo and kp: a pointer
    lda SPELL
    sta lo
    ldy #0
    lda (lo),y
    bpl plain
    ldx #1                      ; newline, space, . , ? !
    stx MAY
    stx MAY+1
    stx MAY+29
    stx MAY+30
    stx MAY+31
    stx MAY+32
    and #$7F
plain:
    beq scores
    sta sym
way:
    iny
    lda (lo),y
    tax
    inc MAY,x
    iny
    iny
    dec sym
    bne way
scores:
.endmacro

.macro SPEAK_AFTER
    .local limit, choose, better, next, find, usual, stop, found, done
    ldx #>NOISE
    lda VOTING
    beq limit
    ldx #>NOISE_WIDE
    lda #0
    sta LEAST
    sta LEAST+1
    beq :+                      ; always
limit:
    lda best
    sec
    sbc #MARGIN
    sta LEAST
    lda best+1
    sbc #0
    sta LEAST+1
:   stx kp
    ldx #0
    stx lo
    stx TOP
    stx TOP+1
choose:
    lda MAY,x
    beq next
    lda SCORE_LO,x
    cmp LEAST
    lda SCORE_HI,x
    sbc LEAST+1
    bcc next
    RANDOM
    tay
    lda (lo),y
    clc
    adc SCORE_LO,x
    sta SUM
    lda SCORE_HI,x
    adc #0
    cmp TOP+1
    bcc next
    bne better
    ldy SUM
    cpy TOP
    bcc next
    beq next                    ; ties go to the earlier letter
better:
    sta TOP+1
    lda SUM
    sta TOP
    stx best_sym
next:
    inx
    cpx #SYMBOLS
    bne choose

    lda VOTING                  ; one step on in the word list
    bne done
    lda SPELL
    sta lo
    lda SPELL+1
    sta kp
    ldy #0
    lda (lo),y
    and #$7F
    beq usual
    tax
find:
    iny
    lda (lo),y
    cmp best_sym
    beq found
    iny
    iny
    dex
    bne find
usual:
    lda best_sym
    beq done                    ; the line is over
    ldx #<WORD_SPACE
    ldy #>WORD_SPACE
    cmp #1
    beq stop
    ldx #<WORD_STOP
    ldy #>WORD_STOP
stop:
    stx SPELL
    sty SPELL+1
    rts
found:
    iny
    lda (lo),y
    sta SPELL
    iny
    lda (lo),y
    sta SPELL+1
done:
    rts
.endmacro
