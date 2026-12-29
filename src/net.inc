; The network in 6502: the memory it uses and the macros every sum goes through.
;
; scripts/compile_net.py turns model/oldman.json into build/net.s: `adc` for every weight,
; or for two and more at once where units share a sum, and calls to these macros around
; them. This is the file to tune: change a macro, run `make test-net`, and it is checked
; letter by letter against scripts/oldman.py and timed.
;
; A state value is 0-6, so 42 of them stay under 256: inside a chunk nothing can carry,
; and carry stays clear from one `adc` to the next. Chunks add up in Y (high) and lo.
;
; Registers inside a unit: X = input symbol, Y = high byte of the sum.

HIDDEN    = 224
; $00-$DF: the state and the most used shared values, as compile_net.py places them (H_n,
; S_n). The other shared values fill all free RAM: $120-$1CF, $2E0, $3E0, $4E0 and $570 to
; the end of the page, $690-$7FF.
MIDDLE    = 3                   ; what the state starts from

bank      = $E0                 ; bank at $8000
sym       = $E1                 ; input symbol
lo        = $E2                 ; low byte of the sum
kp        = $E3                 ; keep: thirds of the old state, 0-2, in bits 6-7
best      = $E4                 ; best score so far, low byte first
best_sym  = $E6
rng       = $E7                 ; 4 bytes
wptr      = $EB                 ; count_weights only, while the network is not in use:
sum       = $ED                 ; shared values live here too

NEW       = $0200               ; the next state; after `settle`, a copy of the state in order;
                                ; while a letter is chosen, the habits that count for it
GATE_C    = $0300               ; the story while he listens, the gist while he speaks, +127
CAND_C    = $0400
SNAP      = $0500               ; the state after his last reply, two values a byte

NOISE     = $C000               ; tables at the start of the fixed bank (build/tables.bin)
BLEND     = $C100
LEVEL     = $C200 + 175         ; from -175 to 256
EIGHT     = $C3B0
SYMBOLS   = 34
BEATS     = 3                   ; newlines after a question: a moment to think, as in train/corpus.py
CARDS     = 5                   ; the deal and the stage; then in `known` the subject

; ---------------------------------------------------------------- sums
; First what must be subtracted is added up: `ldy #high`, `lda`, `adc`... Then TURN, and
; the rest is added. Carry is clear at the start of every chunk.
.macro CHUNK first
    sta lo
    lda first
.endmacro

.macro BORROW                   ; ends a chunk before the turn
    .local none
    adc lo
    bcc none
    dey
    clc
none:
.endmacro

.macro TURN                     ; Y:A = the start - what was added so far
    eor #$FF
.endmacro

.macro CARRY
    .local none
    bcc none
    iny
    clc
none:
.endmacro

.macro CARRY_LO                 ; ends a chunk after the turn
    adc lo
    CARRY
.endmacro

.macro CARRY_LAST
    .local none
    adc lo
    bcc none
    iny
none:
.endmacro

.macro INPUTS table, gist       ; this letter, and the gist
    adc table,x
    CARRY
    adc gist
    CARRY
.endmacro

; The gist starts from the story, which lies where the gist will go. A score starts from habit.
.macro STORY where
    adc where
    CARRY
.endmacro

; ---------------------------------------------------------------- units
; Y:A = gate sum + 11 + shift + $8000. Below -11 the old state goes, from 12 it all stays.
; The compiler picks the shift that makes the sum cheapest. Leaves carry clear.
.macro GATE unit, h, next, shift
    .local none, all, one, done
    cpy #$80
    bcc none
    bne all
    cmp #shift + 23
    bcs all
    .if shift
    cmp #shift
    bcc none
    .endif
    cmp #shift + 11
    bcc one
    lda #$80
    clc
    bne done                    ; always
one:
    lda #$40
    bne done                    ; always
all:
    lda h                       ; all of the old state: no need for the candidate
    sta NEW+unit
    jmp next
none:
    lda #0
done:
    sta kp
.endmacro

; Y:A = candidate sum + 40 + shift + $8000: 0 to 80 above the shift is the sloping part.
; Every way through a unit ends with carry set: the next GATE sum counts on it.
.macro CAND unit, h, shift
    .local slope, low, level, store
    cpy #$80
    beq slope
    bcc low
    lda #6
    bne level                   ; always
low:
    sec
    lda #0
    beq level                   ; always
slope:
    tay
    lda LEVEL-shift,y
level:
    ldy kp
    beq store
    ora kp
    ldy h
    ora EIGHT,y
    tay
    lda BLEND,y
store:
    sta NEW+unit
.endmacro

; ---------------------------------------------------------------- settle
.macro COMMIT unit, h
    lda NEW+unit
    sta h
.endmacro

; One value is in A, from the last one or by `lda`.
.macro AND_ADD other, where     ; carry clear before and after
    adc other
    sta where
.endmacro

.macro AND_LESS other, where, up    ; A - other + the most that other can be. Leaves carry set.
    adc #up
    sbc other
    sta where
.endmacro

; Y:A = story + gist + $807F, clamped to 0-254.
.macro GIST where
    .local in, store
    cpy #$80
    beq in
    lda #0
    bcc store
    lda #254
    bcs store                   ; always
in:
    cmp #255
    bcc store
    lda #254
store:
    sta where
.endmacro

; ---------------------------------------------------------------- choosing a letter
.macro RANDOM                   ; the "XABC" generator: 38 cycles, result in A
    inc rng
    lda rng+1
    eor rng+3
    eor rng
    sta rng+1
    clc
    adc rng+2
    sta rng+2
    lsr
    clc
    adc rng+3
    eor rng+1
    sta rng+3
.endmacro

.macro DICE                     ; before a score
    RANDOM
    tax
.endmacro

.macro SCORE symbol             ; Y:A = score + $8000. Ties go to the earlier letter.
    .local better, no
    clc
    adc NOISE,x
    bcc :+
    iny
:   cpy best+1
    bcc no
    bne better
    cmp best
    bcc no
    beq no
better:
    sta best
    sty best+1
    lda #symbol
    sta best_sym
no:
.endmacro
