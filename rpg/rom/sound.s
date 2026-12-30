; Music and sounds. The NMI calls sound_tick once a frame, also while a picture is being made.
;
; Four voices: 0 a sound of the program's own (the pulse with which he speaks; he is silent
; meanwhile), 1 the tune, 2 the bass, 3 the drums. The notes are in music.inc: see music.py.

.include "nes.inc"
.include "songs.inc"

.export play_song, play_sound, sound_tick, music_switch, sound_on
.export quiet, at_hi, song_new
.exportzp notes

VOICE_VOL = %01010110           ; his voice, when no sound needs the pulse: as in screen.s
SILENT    = $30

.zeropage
notes:    .res 2                ; NMI only

.bss
at_lo:    .res 4                ; the next note of each voice
at_hi:    .res 4                ; 0: this voice has nothing to do
timer:    .res 4                ; frames left of this note
long:     .res 4                ; and of the next ones
vol:      .res 2                ; of the pulses, now; 0: a rest
soft:     .res 2                ; frames until it is softer
loud:     .res 2                ; when a note begins
each:     .res 2
duty:     .res 2
song:     .res 1                ; number + 1
song_new: .res 1                ; the NMI starts this one: number + 1
sound_new: .res 1
three:    .res 1                ; 3 x number of the song
quiet:    .res 1                ; nonzero: no music

.code
; A = song. If it is playing already, it goes on. Keeps X and Y.
play_song:
    clc
    adc #1
    cmp song
    beq :+
    sta song
    sta song_new
:   rts

; A = sound. Keeps X and Y.
play_sound:
    clc
    adc #1
    sta sound_new
    rts

; Power on.
sound_on:
    lda #VOICE_VOL
    sta PULSE_VOL
    lda #%00001000              ; no pitch bend
    sta PULSE_BEND
    sta PULSE_BEND+4
    lda #$0F
    sta APUSTATUS
    ; fall through
hush:
    lda #SILENT
    sta $4004
    sta $400C
    lda #$80
    sta $4008
    sta $400B                   ; and take it over at once
    rts

music_switch:                   ; on or off
    lda quiet
    eor #1
    sta quiet
    bne hush
    rts

; About 150 cycles while the notes last, 700 when all begin.
sound_tick:
    ldy sound_new
    beq @song
    lda sound_lo-1,y
    sta at_lo
    lda sound_hi-1,y
    sta at_hi
    lda sound_duty-1,y
    sta duty
    lda sound_loud-1,y
    sta loud
    lda sound_soft-1,y
    sta each
    lda #1
    sta timer
    lda #0
    sta sound_new
    cpy #SOUND_HIT + 1          ; blows have a noise, too
    bcc @song
    ldy #3
    jsr drum
@song:
    ldy song_new
    beq @play
    lda song_duty-1,y
    sta duty+1
    lda song_loud-1,y
    sta loud+1
    lda song_soft-1,y
    sta each+1
    dey
    sty three
    tya
    asl
    adc three                   ; carry is clear
    sta three
    ldx #3
:   jsr from_start
    lda #1
    sta timer,x
    dex
    bne :-
    stx song_new
    lda quiet
    bne @play
    jsr hush
@play:
    ldx #0
    jsr voice
    lda quiet
    bne @done
    inx
    jsr voice
    inx
    jsr voice
    inx
    jmp voice
@done:
    rts

from_start:                     ; X = voice of the song
    txa
    clc
    adc three
    tay
    lda song_lo-1,y
    sta at_lo,x
    lda song_hi-1,y
    sta at_hi,x
    rts

; X = voice. Keeps X.
voice:
    lda at_hi,x
    beq @done
    dec timer,x
    beq @next
    cpx #2
    bcc @pulse
    bne @done
    lda timer,x
    cmp #2                      ; the bass takes a breath
    bne @done
    lda #$80
    sta $4008
@done:
    rts
@pulse:
    lda vol,x
    cmp #2
    bcc @done
    dec soft,x
    bne @done
    lda each,x
    sta soft,x
    dec vol,x
    jmp volume

@next:
    lda at_lo,x
    sta notes
    lda at_hi,x
    sta notes+1
    ldy #0
@read:
    lda (notes),y
    iny
    cmp #$80
    bcc @note
    cmp #AGAIN
    bcs @end
    and #$7F
    sta long,x
    bne @read                   ; always
@end:
    bne @stop
    jsr from_start
    jmp @next
@stop:
    lda #0
    sta at_hi,x
    cpx #1
    beq @rest
    cpx #2
    beq @rest_bass
    bcs @done                   ; drums end by themselves
    lda #VOICE_VOL
    sta PULSE_VOL
    lda #$0E                    ; or its last note would ring on until he speaks
    sta APUSTATUS
    lda #$0F
    sta APUSTATUS
    rts
@note:
    pha
    tya
    clc
    adc notes
    sta at_lo,x
    lda notes+1
    adc #0
    sta at_hi,x
    lda long,x
    sta timer,x
    pla
    tay
    cpx #2
    beq @bass
    bcs drum
    cpy #0
    beq @rest
    lda loud,x
    sta vol,x
    lda each,x
    sta soft,x
    jsr volume
    txa
    beq :+
    lda period_lo,y
    sta $4006
    lda period_hi,y
    ora #$08
    sta $4007
    rts
:   lda period_lo,y
    sta PULSE_LO
    lda period_hi,y
    ora #$08
    sta PULSE_HI
    rts
@rest:
    lda #0
    sta vol,x
    jmp volume
@rest_bass:
    lda #$80
    sta $4008
    rts
@bass:
    tya
    beq @rest_bass
    lda #$FF
    sta $4008
    lda period_lo,y
    sta $400A
    lda period_hi,y
    ora #$08
    sta $400B
    rts

; X = 0 or 1: its loudness to the chip. Keeps X and Y.
volume:
    lda vol,x
    ora duty,x
    cpx #0
    bne :+
    sta PULSE_VOL
    rts
:   sta $4004
    rts

; Y = 1 kick, 2 hat, 3 snare; 0: nothing.
drum:
    tya
    beq :+
    lda drum_vol-1,y
    sta $400C
    lda drum_tone-1,y
    sta $400E
    lda drum_long-1,y
    sta $400F
:   rts

.rodata
drum_vol:  .byte $01, $12, $02  ; the chip lets the first and the last fade
drum_tone: .byte $0D, $03, $07
drum_long: .byte $08, $18, $08
.include "music.inc"
