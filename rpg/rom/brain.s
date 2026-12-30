; Running the network. Its code fills the switchable banks: see compile.py and speak.inc.
;
; One turn: the cards into `known`, then `listen`; `feed` for every letter of what was chosen;
; `think`; then `speak` and `feed` until a newline. Or, to let him decide what happens next,
; `ballot`, `vote_for` with every letter that stands for something possible, and `vote`.
; Every turn starts with an empty head: all he needs to know is on the cards.

.include "net.inc"
.include "speak.inc"
.include "net_banks.inc"

.export feed, fed, think, thought, speak, spoken, ballot, vote_for, vote, listen, listening, random
.export known, knows
.import banks

MOST = 24                       ; cards at once: 17 is the most any game has had
BEATS_IN = 3                    ; newlines after what he heard, as in rpg/tale.py

.segment "TABLES"
    .incbin "tables.bin"

.bss
known:  .res MOST               ; numbers of cards
knows:  .res 1                  ; how many: at least one
last:   .res 1                  ; the two letters he heard or said last
now:    .res 1

.code
.macro BANK_Y                   ; Y = bank
    tya
    sta banks,y                 ; bus conflict: the ROM byte there equals A
.endmacro

; The cards add up, a signed byte for every unit, and the sum is clamped to a byte. Then
; the state is what it always starts from.
; High bytes of the sums: NEW for the gates, the state itself for the candidates.
CARD = lo                       ; a pointer in lo and kp
OVER = best                     ; two bytes
listen:
    lda #0
    sta last
    sta now
    sta CARD
    ldx #HIDDEN
:   dex
    sta GATE_C,x
    sta CAND_C,x
    sta NEW,x
    sta $00,x
    bne :-
    ldx knows
@card:
    dex
    stx sym
    lda known,x
    pha
    lsr
    lsr
    lsr
    lsr
    lsr
    clc
    adc #CARDS_FIRST
    tay
    BANK_Y
    pla
    and #31
    asl
    ora #$80
    sta CARD+1
    ldy #HIDDEN - 1
    clc
@gate:
    lda (CARD),y
    adc GATE_C,y
    sta GATE_C,y
    bcs @gate_up
@gate_next:
    dey
    cpy #$FF
    bne @gate_clear
    inc CARD+1
    ldx #HIDDEN - 1
    ldy #HIDDEN - 1
    clc
@cand:
    lda (CARD),y
    adc CAND_C,x
    sta CAND_C,x
    bcc :+
    inc $00,x
    clc
:   dey
    dex
    cpx #$FF
    clc                         ; keeps Z
    bne @cand
    ldx sym
    bne @card
    beq @clamp                  ; always
@gate_up:
    tya
    tax
    inc NEW,x
    clc
    bcc @gate_next              ; always
@gate_clear:
    clc
    bcc @gate                   ; always

@clamp:                         ; a byte on a card is 127 + its value, and so is the sum: less 127 * (n - 1)
    ldx knows
    dex
    stx OVER
    txa
    lsr
    sta OVER+1
    lda #0
    ror                         ; 128 * (n - 1)
    sec
    sbc OVER
    sta OVER
    bcs :+
    dec OVER+1
:   ldx #HIDDEN - 1
@unit:
    lda GATE_C,x
    sec
    sbc OVER
    tay
    lda NEW,x
    sbc OVER+1
    jsr to_byte
    sta GATE_C,x
    lda CAND_C,x
    sec
    sbc OVER
    tay
    lda $00,x
    sbc OVER+1
    jsr to_byte
    sta CAND_C,x
    dex
    cpx #$FF
    bne @unit

    lda #MIDDLE
    ldx #HIDDEN
:   dex
    sta NEW,x
    bne :-
    ldy #LETTER_END - 1         ; NEW becomes the state, and what is shared is worked out
    BANK_Y
    jsr $8003
listening:
    rts
to_byte:                        ; A:Y -> 0-254
    bmi @low
    bne @high
    tya
    cmp #255
    bcs @high
    rts
@low:
    lda #0
    rts
@high:
    lda #254
    rts

; X = symbol: one step of the network.
feed:
    stx sym
    ldy #LETTER_FIRST
@bank:
    sty bank
    BANK_Y
    ldx sym
    jsr $8000
    ldy bank
    iny
    cpy #LETTER_END
    bne @bank
    lda now
    sta last
    lda sym
    sta now
fed:
    rts

; He has heard it all: three beats, then the gist of the reply from the state. A new line.
think:
    lda #BEATS_IN
    sta SPELL                   ; free until he speaks
:   ldx #0
    jsr feed
    dec SPELL
    bne :-
    ldy #THINK_FIRST
@bank:
    sty bank
    BANK_Y
    jsr $8000
    ldy bank
    iny
    cpy #THINK_END
    bne @bank
    lda #0
    sta SPELL+1
    sta VOTING
thought:
    rts

; The next letter of his line, in X (symbol number); 0: he is done.
speak:
    ldx last                    ; the row of what tends to follow the last two letters
    ldy now
    clc
    lda habit_lo,x
    adc row_lo,y
    sta lo
    lda habit_hi,x
    adc row_hi,y
    sta kp
    ldy habit_bank,x
    BANK_Y
    ldy #SYMBOLS - 1
:   lda (lo),y
    sta HABIT_AT,y
    dey
    bpl :-
    ldy #SPEAK_FIRST
    BANK_Y
    jsr $8000
spoken:
    ldx best_sym
    rts

; After `think`: an empty ballot, then the letters (X) on it, then the vote.
ballot:
    ldx #SYMBOLS - 1
    lda #0
:   sta MAY,x
    dex
    bpl :-
    rts
vote_for:
    lda #1
    sta MAY,x
    rts
vote:
    lda #1
    sta VOTING
    bne speak                   ; always

random:
    RANDOM
    rts

.rodata
HABITS_PER_BANK = 14
habit_lo:
    .repeat SYMBOLS, i
    .byte <($8000 + (i .mod HABITS_PER_BANK) * SYMBOLS * SYMBOLS)
    .endrepeat
habit_hi:
    .repeat SYMBOLS, i
    .byte >($8000 + (i .mod HABITS_PER_BANK) * SYMBOLS * SYMBOLS)
    .endrepeat
habit_bank:
    .repeat SYMBOLS, i
    .byte HABITS_FIRST + i / HABITS_PER_BANK
    .endrepeat
row_lo:
    .repeat SYMBOLS, i
    .byte <(i * SYMBOLS)
    .endrepeat
row_hi:
    .repeat SYMBOLS, i
    .byte >(i * SYMBOLS)
    .endrepeat
