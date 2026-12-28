; Counting the stones: read banks 0-30, where the network is, and check the sum.
; The NMI never touches the mapper, so switching banks needs no locking.

.include "weights.inc"

.include "net.inc"

.export banks, weights_seek, weights_next_page, count_weights, count_done
.import putc

.code
; Go to the first byte. Returns Y = 0. Preserves X.
weights_seek:
    ldy #0
    sty wptr
    sty bank
select:                         ; Y = bank
    tya
    sta banks,y                 ; bus conflict: the ROM byte there equals A
    lda #$80
    sta wptr+1
    ldy #0
    rts

; Needs Y = 0, returns Y = 0. Preserves X and carry.
weights_next_page:
    inc wptr+1
    bit wptr+1                  ; bit 6 is set only at $C0, one past the window
    bvs @bank
    rts
@bank:
    inc bank
    ldy bank
    bne select                  ; always

; Read all 496 KB, printing a dot every four banks. Result in sum, and
; Z set if it matches. 22 cycles a byte.
count_weights:
    jsr weights_seek
    ldx #0                      ; X = low sum
    stx sum+1
@byte:
    txa
    clc
    adc (wptr),y
    tax
    adc sum+1
    sta sum+1
    iny
    bne @byte
    lda sum+1                   ; end of a page: turn the high sum one bit left
    asl
    adc #0                      ; carry is clear after this
    sta sum+1
    txa
    adc sum+1
    tax
    jsr weights_next_page
    lda wptr+1
    cmp #$80
    bne @byte
    lda bank
    cmp #WEIGHT_BANKS
    beq count_done
    and #3
    bne @byte
    stx sum
    lda #'.'
    jsr putc                    ; keeps Y
    ldx sum
    jmp @byte
count_done:
    stx sum
    cpx #<WEIGHTS_SUM
    bne @bad
    lda sum+1
    cmp #>WEIGHTS_SUM
@bad:
    rts

.rodata
banks:                          ; write bank N over the byte that already holds N
    .repeat 32, i
    .byte i
    .endrepeat

.segment "WEIGHTS"
    .incbin "weights.bin"
