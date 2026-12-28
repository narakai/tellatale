; Running the network. Its code fills the switchable banks: see net.inc.

.include "net.inc"
.include "net_banks.inc"

.export feed, fed, think, thought, pick, picked, forget, listen, listening, settle, random
.export known
.export remember, recall
.export hurry
.import banks
.importzp pressed

.segment "TABLES"
    .incbin "tables.bin"

.bss
known:  .res CARDS              ; the story he has in mind: numbers of cards
hurry:  .res 1                  ; nonzero: give up a letter as soon as a button is pressed

.code
; X = symbol: one step of the network. Returns carry set if it gave up;
; the state is then as before, because only the last bank commits the new one.
feed:
    stx sym
    ldy #LETTER_FIRST
@bank:
    sty bank
    tya
    sta banks,y                 ; bus conflict: the ROM byte there equals A
    lda hurry
    beq @go
    lda pressed
    bne @stop
@go:
    ldx sym
    jsr $8000
    ldy bank
    iny
    cpy #LETTER_END
    bne @bank
    beq fed                     ; always
@stop:
    sec
    rts
fed:
    clc
    rts

; The question is over: make the gist of the reply from the state.
think:
    ldy #THINK_FIRST
@bank:
    sty bank
    tya
    sta banks,y
    jsr $8000
    ldy bank
    iny
    cpy #THINK_END
    bne @bank
thought:
    rts

; Returns the next letter in X (symbol number).
pick:
    lda #0
    sta best
    sta best+1
    ldy #PICK_FIRST
    tya
    sta banks,y
    jsr $8000
picked:
    ldx best_sym
    rts

; Back to the state every conversation starts from.
forget:
    ldx #HIDDEN
    lda #MIDDLE
:   dex
    sta NEW,x
    bne :-
    jmp settle

; Before a question: put the story in mind. The cards in `known` are pages in the CARDS
; bank, 127 + a signed byte for every unit; add them and clamp to 0-254. 42,000 cycles.
; Uses zero page where shared values live: forget or recall must follow before feed.
CARD_AT  = $00                  ; five pointers
card_low = $0A
listen:
    ldy #CARDS_FIRST
    tya
    sta banks,y
    ldx #0
    ldy #0
@pointer:
    lda #0
    sta CARD_AT,y
    lda known,x
    asl
    adc #$80                    ; carry is clear
    sta CARD_AT+1,y
    iny
    iny
    inx
    cpx #CARDS
    bne @pointer
    ldy #0
@gate:
    jsr @add
    sta GATE_C,y
    iny
    cpy #HIDDEN
    bne @gate
    ldx #2 * (CARDS - 1)
:   inc CARD_AT+1,x
    dex
    dex
    bpl :-
    ldy #0
@cand:
    jsr @add
    sta CAND_C,y
    iny
    cpy #HIDDEN
    bne @cand
    beq listening               ; always
@add:
    ldx #0
    clc
    lda (CARD_AT),y
    .repeat CARDS - 1, i
    adc (CARD_AT+2+2*i),y
    bcc :+
    inx
    clc
:
    .endrepeat
    sec
    sbc #<(127 * (CARDS - 1))
    sta card_low
    txa
    sbc #>(127 * (CARDS - 1))
    bmi @low
    bne @high
    lda card_low
    cmp #255
    bcs @high
    rts
@low:
    lda #0
    rts
@high:
    lda #254
    rts

listening:
    rts

; The state after his last reply, kept while a question is tried out: two values a byte.
HALF = HIDDEN / 2
remember:
    ldx #HALF
:   dex
    lda NEW,x                   ; still the state: no letter has been started since
    asl
    asl
    asl
    ora NEW+HALF,x
    sta SNAP,x
    cpx #0
    bne :-
    rts

recall:
    ldx #HALF
:   dex
    lda SNAP,x
    and #7
    sta NEW+HALF,x
    lda SNAP,x
    lsr
    lsr
    lsr
    sta NEW,x
    cpx #0
    bne :-
; NEW becomes the state, and everything shared is worked out.
settle:
    ldy #SETTLE_FIRST
    tya
    sta banks,y
    jmp $8000

random:
    RANDOM
    rts
