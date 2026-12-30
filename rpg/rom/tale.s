; The rules of the second tale: the road, the choices, the die, the fights, the bag.
;
; The same rules as rpg/game.py, in the same order, down to the last random number: test_tale.py
; plays whole games against it. The network has two jobs, `tell` and `pick`; what it needs to know
; goes up on cards (as in `mind`, rpg/tale.py). The world itself is data: see data.py.

.include "nes.inc"
.include "names.inc"
.include "pictures.inc"
.include "songs.inc"

.export tale
.export chosen, rolled, asked
.import putc, wait_page, clear_text, row_start, row_show, wait_frames, row_buf, row_len, thinking
.import show, stage, across, alone, label_at, dark, light, fade_in, heroes_in, hero_swap, flash
.import title_in, boot_pictures, play_song, play_sound, quiet
.export place_title_lo, place_title_hi, titling
.importzp pressed, frame, ptr, waiting
.import feed, think, listen, speak, ballot, vote_for, vote, random, known, knows

NEWLINE = $0A
NONE    = $FF
LINES   = 4
HUD_COLS = 10                   ; hearts and gold
MOST    = 24                    ; cards, as in brain.s
LONGEST = 110                   ; letters in one line of his
CHOICES = 4
SPACE   = 1                     ; symbols
ESCAPE  = 9                     ; to run from a fight
STRUCK  = 11                    ; to be hit
COVERED = 16                    ; behind your guard
EDGE    = 5                     ; what an opening is worth
WAY_IN  = P_TOWER_DOOR - P_EVENTS

.zeropage
src:       .res 2               ; kept across `letter`, not across `tell`

.bss
; ---- one game; all zero when it starts
game:
facts:     .res FACTS           ; what you own first; nonzero: true
friends:   .res PEOPLE
met:       .res PEOPLE
seen:      .res EVENTS
hearts:    .res 1
gold:      .res 1
wounds:    .res 1               ; the dragon's
cold:      .res 1               ; you left somebody behind
innocent:  .res 1               ; the suspect is a friend
step:      .res 1
game_end:
; ---- names for the blanks: which one, or NONE
names:
who:       .res 1
she:       .res 1
fears:     .res 1               ; item
where:     .res 1
what:      .res 1               ; the thing here, or the one you promised to find
gift:      .res 1
suspect:   .res 1
hero:      .res 1
lost:      .res 1
; ---- more that can be NONE
thing:     .res 1               ; lost here
giver:     .res 1               ; whom you promised something
promised:  .res 1               ; and what
reward:    .res 1
names_end:
secret:    .res 1
place:     .res 1
path:      .res 1               ; where the fork leads
; ---- this turn
part:      .res 1
turn:      .res 1
heard:     .res 2               ; the label of what you chose
option:    .res 2               ; the choice itself
effects:   .res 1               ; where in it
won:       .res 1               ; nonzero: it went well
; ---- choosing
menu_n:    .res 1
menu_lo:   .res CHOICES         ; labels
menu_hi:   .res CHOICES
menu_id:   .res CHOICES         ; whatever they stand for
row:       .res 1
special:   .res 8
plain:     .res 8
specials:  .res 1
plains:    .res 1
options:   .res ITEMS           ; nonzero: could be the gift
; ---- the die and the fight
need:      .res 1
die:       .res 1
foe_left:  .res 1
bonus:     .res 1
trick:     .res 1
scared:    .res 1
; ---- writing
to_row:    .res 1               ; nonzero: into row_buf, else he says it
out:       .res 1               ; where in row_buf
gap:       .res 1               ; 1 after a space, 2 after another: a name comes
capital:   .res 1
stopped:   .res 1               ; nonzero: the last letter ends a sentence
word:      .res TEXT_COLS
word_len:  .res 1
col:       .res 1
text_line: .res 1
texting:   .res 1               ; nonzero: something is in the box
left:      .res 1
at:        .res 1
sign:      .res 1
flags:     .res 1
symbol:    .res 1
temp:      .res 1
limit:     .res 1
titling:   .res 1               ; nonzero: the title waits for you
blink:     .res 1               ; what it shows
heard_off: .res 1
picking:   .res 1               ; nonzero: the menu is the four heroes

.macro POINT to, from           ; a pointer, low byte first
    lda from
    sta to
    lda from+1
    sta to+1
.endmacro

.macro SONG number
    lda #number
    jsr play_song
.endmacro
.macro SOUND number
    lda #number
    jsr play_sound
.endmacro

.code
; ---------------------------------------------------------------- the title
title:
    jsr title_in
    SONG SONG_TITLE
    lda #NONE
    sta blink
    sta heard_off
    jsr @draw
    jsr row_start               ; waits until it is drawn
    jsr fade_in
    lda #0
    sta pressed
    inc titling
@wait:
    jsr random                  ; no two games begin at the same moment
    jsr @draw
    lda pressed
    and #BTN_A | BTN_START
    beq @wait
    lda #0
    sta pressed
    sta titling
    SOUND SOUND_OK
    jsr dark
    jmp boot_pictures

@draw:                          ; what has changed of the two lines
    lda quiet
    cmp heard_off
    beq @press
    sta heard_off
    tay
    lda #<T_MUSIC_ON
    ldx #>T_MUSIC_ON
    dey
    bne :+
    lda #<T_MUSIC_OFF
    ldx #>T_MUSIC_OFF
:   jsr row_text
    lda #<MUSIC_AT
    ldy #>MUSIC_AT
    jmp row_show
@press:
    lda frame
    and #$20
    cmp blink
    beq @done
    sta blink
    tay
    lda #<T_PRESS
    ldx #>T_PRESS
    cpy #0
    beq :+
    jsr row_start
    jmp @show
:   jsr row_text
@show:
    lda #<PRESS_AT
    ldy #>PRESS_AT
    jmp row_show
@done:
    rts

; ---------------------------------------------------------------- the tale
tale:
    jsr begin
    lda #P_TALE
@opening:
    ldx #PIC_TELLER             ; the old man; then you
    ldy #NONE
    cmp #P_YOU
    bne :+
    ldx #T_HELP
    stx label_at
    ldx #NONE
    ldy hero
:   stx across
    sty alone
    pha
    jsr scene
    pla
    jsr tell_event
    lda part
    clc
    adc #1
    cmp #P_YOU + 1
    bne @opening
@road:
    ldx step
    inc step
    lda steps,x
    bpl @there
    cmp #$FE
    beq @top
    lda path
@there:
    jsr arrive
    lda place
    cmp #AT_FORK
    bne @next
    lda #P_FORK
    jsr play_event
    jmp @road
@next:
    jsr happens_next
    jmp @road
@top:
    lda #AT_TOP
    jsr arrive
    lda #P_FIRE
    jsr play_event
    lda #P_WORD
    jsr play_event
    lda #P_END
    jsr play_event              ; does not come back

; The tale has an end, wherever we are. A = which.
over:
    ldx #$FF
    txs
    pha
    tax
    lda end_song,x
    jsr play_song
    cpx #END_DEAD               ; back in the tavern; else he tells it first
    bne :+
    jsr back_home
:   jsr status
    lda #NONE
    sta gift
    sta reward
    sta thing
    jsr set_who
    jsr set_what
    pla
    pha
    clc
    adc #P_ENDS
    jsr tell_event
    pla
    cmp #END_DEAD
    beq :+
    jsr back_home
    jsr place_music
    lda #P_AFTER
    jsr tell_event
:   jmp tale

; Who are you? Then the cards of this tale are dealt.
begin:
    lda #NONE
    sta place                   ; no bag yet
    jsr title
    jsr heroes_in
    jsr light
    lda #<T_ASK
    ldx #>T_ASK
    jsr row_text
    lda #<ASK_AT
    ldy #>ASK_AT
    jsr row_show
    jsr row_start               ; waits until it is drawn
    jsr fade_in
    ldx #HEROES
    stx menu_n
:   dex
    lda hero_label_lo,x
    sta menu_lo,x
    lda hero_label_hi,x
    sta menu_hi,x
    txa
    bne :-
    inc picking
    jsr choose
    dec picking
    pha

    lda #0
    ldx #game_end - game
:   dex
    sta game,x
    bne :-
    ldx #names_end - names
    lda #NONE
:   dex
    sta names,x
    bne :-
    pla
    sta hero
    tax
    inc facts + X_FIGHTER,x
    lda hero_hearts,x
    sta hearts
    lda hero_start,x
    tax
    inc facts,x
    lda #2
    sta gold
    jsr one_of_3
    sta lost
    jsr one_of_3
    sta suspect
    jsr one_of_3
    sta secret
    jsr clear_text
    lda #AT_TAVERN
    ; fall through

; A = place. Its name alone, on black, while he thinks of what may happen there.
arrive:
    cmp place
    beq :+
    sta place
    sta label_at
    jsr place_music
    lda place
    cmp #AT_FORK
    bcc :+
    lda #NONE                   ; no name for it
:   sta where
    lda place
    cmp #AT_FORK
    bcs :+                      ; there he need not think
    lda #PIC_BACK_NOTHING
    sta stage
    lda #NONE
    sta alone
    sta across
    jmp seen_now
:   rts

; The old man again, in his tavern.
back_home:
    lda #AT_TAVERN
    sta place
    sta label_at
    lda #PIC_TELLER
    sta across
    lda #NONE
    sta alone
; What `across`, `alone` and `label_at` say, in this place.
scene:
    ldx place
    lda place_picture,x
    sta stage
seen_now:
    jsr show
    jmp status

place_music:
    ldx place
    lda place_song,x
    jmp play_song

; A = part: the hero, and across from him what it is about.
scene_of:
    tax
    lda hero
    sta alone
    lda part_backdrop,x
    pha
    lda part_picture,x
    bpl :+
    ldy who
    lda who_picture,y
:   sta across
    ldy place
    sty label_at
    cmp #PIC_DRAGON
    bne :+
    ldy #NONE                   ; no room for a name
    sty label_at
:   pla
    bmi scene
    sta stage
    bpl seen_now                ; always

one_of_3:
    lda #3
    jmp below

; He picks one of what may happen here: an event, somebody, or somebody again.
happens_next:
    lda #P_NEXT
    jsr think_about
    ldx place
    lda place_bit,x
    sta temp
    ldx #0
@event:
    lda event_places,x
    and temp
    beq @not
    lda seen,x
    bne @not
    lda event_when,x
    cmp #NONE
    beq @may
    jsr true
    bcc @not
@may:
    jsr vote_letter
@not:
    inx
    cpx #EVENTS
    bne @event
    lda place                   ; nobody stands before the tower
    cmp #AT_TOWER
    bne @people
    lda facts + X_INSIDE
    beq @again
@people:
    ldx #0
@one:
    lda who_places,x
    and temp
    beq :+
    lda met,x
    bne :+
    txa
    pha
    clc
    adc #EVENTS
    tax
    jsr vote_letter
    pla
    tax
:   inx
    cpx #PEOPLE
    bne @one
@again:
    ldx giver
    bmi :+
    ldy promised
    lda facts,y
    beq :+
    ldx #EVENTS + PEOPLE
    jsr vote_letter
:   jsr voted
    cmp #EVENTS
    bcs :+
    adc #P_EVENTS               ; carry is clear
    jmp play_event
:   sbc #EVENTS                 ; carry is set
    cmp #PEOPLE
    bcc meet

    lda promised                ; you found it: back to who lost it
    sta thing
    lda giver
    jsr set_who
    jsr set_what
    lda #P_RETURN
    jsr play_event
    lda #NONE
    sta giver
    bne leave                   ; always

; A = who. What is wrong, he picks, too.
meet:
    pha
    jsr set_who
    pla
    tax
    inc met,x
    lda #P_TROUBLE
    jsr think_about
    ldx who
    lda who_never,x
    sta temp
    ldx #0
@trouble:
    lsr temp
    bcs @not
    cpx #P_LOST - P_TROUBLES
    bne @may
    lda giver                   ; one promise at a time
    bpl @not
@may:
    jsr vote_letter
@not:
    inx
    cpx #TROUBLES
    bne @trouble
    jsr voted
    clc
    adc #P_TROUBLES
    cmp #P_LOST
    bne @play
    lda #P_THING
    jsr think_about
    ldx #0
:   jsr vote_letter
    inx
    cpx #ITEMS
    bne :-
    jsr voted
    sta thing
    jsr set_what
    lda #P_LOST
@play:
    jsr play_event
leave:
    lda #NONE
    sta thing
    jsr set_who
    jmp set_what

; A = part. He begins, you choose, the die falls, he goes on.
play_event:
    sta part
    cmp #P_TROUBLES
    bcs :+
    sbc #P_EVENTS - 1           ; carry is clear
    tax
    inc seen,x
    cpx #WAY_IN
    bne :+
    inc facts + X_INSIDE
:   lda #NONE
    sta gift
    sta reward
    lda part
    jsr scene_of
    lda part
    jsr tell_event
    jsr offers
    jsr choose
    tax
    lda menu_id,x
    jsr set_option

    ldy #0
    lda (src),y
    sta heard
    iny
    lda (src),y
    sta heard+1
    ldx #1
    stx won
    iny
    lda (src),y                 ; the roll
    beq @done
    cmp #1
    beq @fight
    sta temp
    iny
    lda (src),y
    and #$20                    ; the last blow: every wound helps
    beq @roll
    lda wounds
    asl
    asl
    eor #$FF
    sec
    adc temp
    sta temp
@roll:
    lda temp
    jsr roll
    jmp @fell
@fight:
    jsr fight
@fell:
    lda #0
    rol
    sta won
@done:
    POINT src, option
    ldy #5
    lda won
    beq :+
    dey
:   lda (src),y
    sta effects
    ldy #3
    lda (src),y
    and #$10                    ; call for help: which friend, he picks
    beq @give
    lda part
    pha
    lda #P_HELPER
    jsr think_about
    ldx #0
:   lda friends,x
    beq :+
    txa
    pha
    clc
    adc #EVENTS
    tax
    jsr vote_letter
    pla
    tax
:   inx
    cpx #PEOPLE
    bne :--
    jsr voted
    sec
    sbc #EVENTS
    jsr set_who
    pla
    sta part
@give:
    jsr give
    lda #BADLY
    ldx won
    beq :+
    lda #WELL
:   sta turn
    jsr tell
    jsr happen
    jmp status

; A = number of the choice in this event: src and option point to it.
set_option:
    asl
    tay
    iny
    ldx part
    lda event_lo - P_EVENTS,x
    sta ptr
    lda event_hi - P_EVENTS,x
    sta ptr+1
    lda (ptr),y
    sta src
    sta option
    iny
    lda (ptr),y
    sta src+1
    sta option+1
    rts

; ---------------------------------------------------------------- what you may choose
; The special ones first, then what anybody can do; at most four.
offers:
    lda #0
    sta specials
    sta plains
    sta at
@choice:
    lda at
    jsr set_option
    ldy #3
    lda (src),y
    sta flags
    bpl :+                      ; not with an animal
    ldx who
    cpx #WOLF
    beq @no
:   ldy #6
@need:
    lda (src),y
    cmp #NONE
    beq @fresh
    jsr true
    bcc @no
    iny
    bne @need                   ; always
@fresh:
    ldy #4                      ; a gift you have is no gift: then this is not on offer
    lda (src),y
    tay
@effect:
    lda (src),y
    beq @yes
    iny
    cmp #$20
    bcs @effect
    and #$0F
    sta left
    lda #0
    sta temp
:   lda (src),y
    tax
    iny
    lda facts,x
    bne :+
    inc temp
:   dec left
    bne :--
    lda temp
    bne @effect
@no:
    jmp @next
@yes:
    lda at
    bit flags
    bvc @plain
    ldx specials
    sta special,x
    inc specials
    bne @next                   ; always
@plain:
    ldx plains
    sta plain,x
    inc plains
@next:
    inc at
    ldx part
    lda event_lo - P_EVENTS,x
    sta ptr
    lda event_hi - P_EVENTS,x
    sta ptr+1
    ldy #0
    lda at
    cmp (ptr),y
    beq :+
    jmp @choice
:

    lda #CHOICES                ; two places are for the plain ones, if there are two
    ldx plains
    cpx #2
    bcc :+
    ldx #2
:   stx temp
    sec
    sbc temp
    cmp specials
    bcs :+
    sta specials
:   lda #CHOICES
    sec
    sbc specials
    sta left                    ; room
@drop:
    lda left
    cmp plains
    bcs @list
    lda plains
    jsr below
    tax
    dec plains
:   lda plain+1,x
    sta plain,x
    inx
    cpx plains
    bcc :-
    bcs @drop                   ; always
@list:
    ldx #0
    stx menu_n
:   cpx specials
    beq :+
    lda special,x
    jsr offer
    ldx menu_n
    bne :-                      ; always
:   ldx #0
:   cpx plains
    beq @done
    stx at
    lda plain,x
    jsr offer
    ldx at
    inx
    bne :-                      ; always
@done:
    rts

offer:                          ; A = number of the choice
    ldx menu_n
    sta menu_id,x
    jsr set_option
    ldy #0
    lda (src),y
    pha
    iny
    lda (src),y
    tay
    pla
    tax
    ; fall through

; Y:X = a label, high and low.
add_label:
    txa
    ldx menu_n
    sta menu_lo,x
    tya
    sta menu_hi,x
    inc menu_n
    rts

; A = condition (see data.py): carry set if it is true. Keeps X and Y.
true:
    sta sign
    stx limit
    and #$7F
    cmp #GOLD
    bcs @gold
    cmp #X_FRIEND
    bcs @look
    tax
    lda facts,x
@flag:
    cmp #1
    jmp @flip
@gold:
    and #$3F
    sta need
    lda gold
    cmp need
@flip:
    bit sign
    bpl :+
    lda #0
    ror
    eor #$80
    asl
:   ldx limit
    rts
@look:
    beq @friend
    cmp #X_THING
    bcs @thing
    ldx who                     ; somebody to fight?
    lda #0
    cpx #NONE
    beq @flag
    lda foe_hearts,x
    jmp @flag
@friend:
    ldx #PEOPLE - 1
    lda #0
:   ora friends,x
    dex
    bpl :-
    jmp @flag
@thing:                         ; have you got what is lost here? Or is it missing?
    ldx thing
    lda #0
    cpx #NONE
    beq :+
    lda facts,x
:   sta need
    lda sign
    and #1
    eor #1
    eor need
    jmp @flag
.assert X_THING & 1 && X_MISSING = X_THING + 1 && X_FRIEND + 2 = X_THING, error

; ---------------------------------------------------------------- the menu
; Returns A = the row you chose; its label stays in the box.
choose:
    lda #0
    sta row
    sta pressed
    ldx #0
:   jsr draw_option
    inx
    cpx menu_n
    bne :-
asked:
@wait:
    jsr random                  ; nobody presses a button at the same moment twice
    lda pressed
    beq @wait
    ldx #0
    stx pressed
    ldx row
    asl
    bcs @done                   ; A
    bit bag_buttons
    beq :+
    jsr bag
    jmp @wait
:   and #(BTN_START | BTN_UP | BTN_DOWN) << 1
    beq @wait
    asl
    asl
    asl
    bcs @done                   ; start
    bmi @up
    inx
    cpx menu_n
    bne @move
    ldx #0
    beq @move                   ; always
@up:
    dex
    bpl @move
    ldx menu_n
    dex
@move:
    SOUND SOUND_MOVE
    lda row
    stx row
    tax
    jsr draw_option             ; without the cursor
    ldx row
    jsr draw_option
    lda picking
    beq @wait
    jsr hero_swap               ; X = row
    jmp @wait
@done:
    SOUND SOUND_OK
    ldx #0                      ; the others go
@others:
    cpx row
    beq :+
    cpx menu_n
    bcs :+
    jsr row_start
    jsr show_line
:   inx
    cpx #LINES
    bne @others
    ldx row
    beq chosen
    lda #0                      ; and it moves to the top
    sta row
    lda menu_lo,x
    sta menu_lo
    lda menu_hi,x
    sta menu_hi
    txa
    pha
    jsr row_start
    jsr show_line
    ldx #0
    jsr draw_option
    pla
    tax
chosen:
    txa
    rts

; Row X of the menu. Keeps X.
draw_option:
    jsr row_start
    cpx row
    bne :+
    lda #'>'
    sta row_buf
:   txa
    pha
    lda menu_lo,x
    sta src
    lda menu_hi,x
    sta src+1
    lda #1
    sta to_row
    sta out
    jsr start_text
    jsr spell
    pla
    tax
show_line:
    lda line_at_lo,x
    ldy line_at_hi,x
    jmp row_show

; ---------------------------------------------------------------- dice
; 0 to A - 1, all equally likely.
below:
    sta limit
:   jsr random
    and #31
    cmp limit
    bcs :-
    rts

d20:
    lda #20
    jsr below
    clc
    adc #1
    rts

; A = what you need, signed. A 1 always fails. Carry set: good.
roll:
    cmp #0
    bmi :+
    cmp #2
    bcs :++
:   lda #2
:   sta need
    jsr d20
    sta die
rolled:
    lda #<T_NEED
    ldx #>T_NEED
    ldy need
    cpy #10
    bcc :+
    lda #<T_NEED_10
    ldx #>T_NEED_10
:   jsr row_text
    ldy #10
    lda need
    cmp #10
    bcc :+
    iny
:   jsr number
    ldx #1
    jsr show_line
    lda frame
    and #15
    sta at
    lda #10
    sta left
@tumble:
    SOUND SOUND_TICK
    jsr row_start
    ldx at
    inc at
    lda faces,x
    ldy #2
    jsr number
    ldx #2
    jsr show_line
    lda left                    ; slower and slower
    lsr
    eor #7
    jsr wait_frames
    dec left
    bne @tumble
    jsr row_start
    lda die
    ldy #2
    jsr number
    lda #6
    sta out
    lda #<T_NO
    ldx #>T_NO
    ldy die
    cpy need
    ldy #SOUND_BAD
    bcc :+
    lda #<T_YES
    ldx #>T_YES
    ldy #SOUND_GOOD
:   pha
    tya
    jsr play_sound
    pla
    jsr text_at
    ldx #2
    jsr show_line
    lda #30
    jsr wait_frames
    lda die
    cmp need
    rts

; ---------------------------------------------------------------- fights: no telling, only rules
ACT_STRIKE = 0
ACT_GUARD  = 1
ACT_USE    = 2
ACT_TRICK  = 3
ACT_DRINK  = 4
ACT_RUN    = 5

.macro LABEL line, act
    lda #act
    ldx #<line
    ldy #>line
    jsr add_act
.endmacro
.macro FIXED line
    lda #<line
    ldx #>line
    jsr fixed
.endmacro

; Carry set: won. Carry clear: you ran.
fight:
    ldx who
    lda foe_hearts,x
    sta foe_left
    lda #0
    sta bonus
    sta scared
    lda #1
    sta trick
    SONG SONG_BATTLE
@round:
    lda foe_left
    beq @won
    bpl @on
@won:
    jsr place_music
    FIXED F_won
    jsr page
    sec
    rts
@on:
    jsr page
    jsr status
    lda #0
    sta menu_n
    LABEL L_strike, ACT_STRIKE
    LABEL L_guard, ACT_GUARD
    ldx fears
    lda scared
    bne @trick
    lda facts,x
    beq @trick
    lda use_item_lo,x
    ldy use_item_hi,x
    tax
    lda #ACT_USE
    bne @third                  ; always
@trick:
    lda trick
    beq @last
    ldx hero
    lda trick_lo,x
    ldy trick_hi,x
    tax
    lda #ACT_TRICK
@third:
    jsr add_act
@last:
    lda facts + X_POTION
    beq @run
    lda hearts
    cmp #1
    bne @run
    LABEL L_drink, ACT_DRINK
    jmp @ask
@run:
    LABEL L_run, ACT_RUN
@ask:
    jsr choose
    inc thinking                ; the first word wipes the box
    tax
    lda menu_id,x
    beq @strike
    cmp #ACT_TRICK
    beq @strike
    cmp #ACT_GUARD
    beq @guard
    cmp #ACT_USE
    beq @use
    cmp #ACT_DRINK
    beq @drink
    lda #ESCAPE
    jsr roll
    bcc :+
    jsr place_music
    FIXED F_away
    jsr page
    clc
    rts
:   FIXED F_stay
@struck:
    lda #STRUCK
@try:
    jsr struck
    jmp @round
@guard:
    lda #EDGE
    sta bonus
    FIXED F_guard
    lda #COVERED
    bne @try                    ; always
@drink:
    dec facts + X_POTION
    lda #2
    jsr heal
    FIXED F_drink
    jmp @round
@use:
    inc scared
    dec foe_left
    lda #EDGE
    sta bonus
    FIXED F_fear
    jmp @round
@strike:
    pha                         ; 0, or the trick
    cmp #ACT_STRIKE
    beq :+
    dec trick
:   ldx who
    ldy hero
    lda foe_tough,x
    sec
    sbc hero_skill,y
    sec
    sbc bonus
    ldx #0
    stx bonus
    jsr roll
    pla
    bcc @miss
    dec foe_left
    cmp #0
    beq :+
    dec foe_left
    SOUND SOUND_HIT
    FIXED F_hard
    jmp @round
:   SOUND SOUND_HIT
    FIXED F_hit
    jmp @round
@miss:
    FIXED F_miss
    jmp @struck

add_act:                        ; A = act, Y:X = label
    pha
    jsr add_label
    pla
    ldx menu_n
    sta menu_id-1,x
    rts

; A = what it needs to hit you.
struck:
    sta need
    jsr d20
    cmp need
    bcc :+
    FIXED F_hurt
    lda #1
    jmp hurt_you
:   FIXED F_safe
    rts

; ---------------------------------------------------------------- what happens
; A = hearts lost.
hurt_you:
    sta temp
    lda hearts
    sec
    sbc temp
    sta hearts
    ldx #14
    stx flash
    SOUND SOUND_HURT
    lda hearts
    cmp #0
    beq @dead
    bmi @dead
    rts
@dead:
    lda #0
    sta hearts
    jsr page
    lda #END_DEAD
    jmp over

heal:
    pha
    SOUND SOUND_GAIN
    pla
    clc
    adc hearts
    cmp #MOST_HEARTS + 1
    bcc :+
    lda #MOST_HEARTS
:   sta hearts
    rts

; Gifts and rewards, before he speaks of them.
give:
    POINT src, option
    ldy effects
@effect:
    lda (src),y
    beq @done
    iny
    cmp #$20
    bcc @gift
    cmp #D_LOOT
    beq @loot
    cmp #D_REWARD
    bne @effect
    sty at
    jsr any_item
    lda #0                      ; the kinds he has for you
    sta limit
    ldx #3
:   jsr weight
    clc
    adc limit
    sta limit
    dex
    bpl :-
    lda limit
    jsr below
    ldx #0
:   sta temp
    jsr weight
    sta limit
    lda temp
    sec
    sbc limit
    bcc :+
    inx
    bne :-                      ; always
:   stx reward
    cpx #R_GIFT
    bne @next
    beq @item                   ; always
@loot:
    sty at
    lda #R_LOOT
    sta reward
    jsr any_item
@item:
    jsr find
@next:
    ldy at
    bne @effect                 ; always
@done:
    rts
@gift:
    and #$0F
    sta left
    ldx #ITEMS - 1
    lda #0
:   sta options,x
    dex
    bpl :-
:   lda (src),y
    iny
    tax
    lda facts,x
    bne :+
    inc options,x
:   dec left
    bne :--
    sty at
    beq @item                   ; always

; Everything you do not own, but for what is lost here.
any_item:
    ldy #0
    ldx #ITEMS - 1
@item:
    lda #0
    cpx thing
    beq :+
    lda facts,x
    eor #1
    beq :+
    iny
:   sta options,x
    dex
    bpl @item
    sty left                    ; how many
    rts

; A = weight of reward X. Keeps X.
weight:
    cpx #R_GIFT
    bne :+
    lda left
    beq @no
:   cpx #R_TRUTH
    bne :+
    lda facts + X_KNOWS
    bne @no
    lda who
    cmp #WOLF
    beq @no
:   lda reward_weight,x
    rts
@no:
    lda #0
    rts

; One of `options` goes into the bag. What you promised to find turns up sooner.
find:
    lda #0
    sta limit
    ldx #0
:   jsr likely
    clc
    adc limit
    sta limit
    inx
    cpx #ITEMS
    bne :-
    lda limit
    beq @none
    jsr below
    ldx #0
:   sta temp
    jsr likely
    sta limit
    lda temp
    sec
    sbc limit
    bcc :+
    inx
    bne :-                      ; always
:   stx gift
    SOUND SOUND_GAIN
    lda #1
    sta facts,x
    cpx #X_LETTER               ; it is about him, and you can read
    bne @none
    sta facts + X_KNOWS
@none:
    rts

likely:
    lda options,x
    beq :+
    ldy giver
    bmi :+
    cpx promised
    bne :+
    lda #LUCK
:   rts

; Everything else, after he has spoken.
happen:
    POINT src, option
    ldy effects
effect:
    lda (src),y
    beq happened
    iny
    sty at
    pha
    and #$0F
    sta temp
    pla
    lsr
    lsr
    lsr
    lsr
    tax
    lda kind_hi - 1,x
    pha
    lda kind_lo - 1,x
    pha
    lda temp                    ; A = the low half, X = who
    ldx who
    rts                         ; to the kind, and from there to `next`
next:
    ldy at
    bne effect                 ; always
happened:
    rts

gifts:                          ; in the bag already
    clc
    adc at
    sta at
    jmp next
hearts_up:
    jsr heal
    jmp next
hearts_down:
    jsr hurt_you
    jmp next
gold_up:
    pha
    SOUND SOUND_GAIN
    pla
    clc
    adc gold
set_gold:
    sta gold
    jmp next
gold_down:
    sta temp
    lda gold
    sec
    sbc temp
    bcs set_gold
    lda #0
    beq set_gold                ; always
used:
    tay
drop:
    lda #0
    sta facts,y
    jmp next
the_end:
    jmp over
road:
    sta path
    jmp next
deed:
    tay
    beq @use
    dey
    beq @friend
    dey
    beq @cold
    dey
    beq @promise
    dey
    beq @reward
    dey
    beq @reward
    dey
    beq @innocent
    dey
    beq @met
    dey
    beq @knows
    dey
    beq @asleep
    dey
    beq @hurt
    inc facts + X_TRUST
    jmp next
@use:
    ldy what
    jmp drop
@friend:
    lda #1
    sta friends,x
    jmp next
@cold:
    inc cold
    jmp next
@promise:
    stx giver
    lda thing
    sta promised
    jsr set_what
    jmp next
@innocent:
    inc innocent
    jmp next
@met:
    inc facts + X_MET
    jmp next
@asleep:
    inc facts + X_ASLEEP
    jmp next
@hurt:
    inc wounds
    jmp next
@reward:
    ldy reward
    lda #1
    cpy #R_GOLD
    bne :+
    jmp gold_up
:   cpy #R_HEART
    bne :+
    jmp hearts_up
:   cpy #R_TRUTH
    bne :+
@knows:
    lda #1
    sta facts + X_KNOWS
:   jmp next

; A = who, or NONE.
set_who:
    sta who
    tax
    bmi :+
    lda who_she,x
    ldy foe_fears,x
    sta she
    sty fears
    rts
:   sta she
    sta fears
    rts

set_what:
    ldx thing
    bpl :+
    ldx giver
    bmi :+
    ldx promised
:   stx what
    rts

; ---------------------------------------------------------------- the network's two jobs
; A = part: he begins something.
tell_event:
    sta part
    lda #SAY
    sta turn
; He says a line about `part` and `turn`; you read it.
tell:
    lda #1
    sta thinking
    jsr cards
    jsr listen
    lda turn
    cmp #SAY
    beq @think
    POINT src, heard            ; he hears what you chose
    ldy #0
:   sty at
    lda (src),y
    cmp #NONE
    beq @think
    tax
    jsr feed
    ldy at
    iny
    bne :-                      ; always
@think:
    jsr think
    lda #0
    sta to_row
    jsr start_text
    lda #LONGEST
    sta left
@letter:
    jsr speak
    beq @end
    stx symbol
    jsr letter
    ldx symbol
    jsr feed
    dec left
    bne @letter
@end:
    lda gap
    cmp #2
    bne told
    ldx #0                      ; a name that never came
    jsr letter
told:
    ; fall through

; What is in the box, to its end; then it is empty again.
page:
    lda texting
    beq :+
    jsr flush
    lda #0
    sta texting
    sta thinking
    jsr wait_page
:   rts

; A = part: he thinks about what comes next. Then `vote_letter` for all that may, and `voted`.
think_about:
    sta part
    lda #PICK
    sta turn
    lda #1
    sta thinking
    jsr cards
    jsr listen
    jsr think
    jmp ballot

; X = number, 0 for "a". Keeps X.
vote_letter:
    txa
    pha
    clc
    adc #LETTER_A
    tax
    jsr vote_for
    pla
    tax
    rts

voted:
    jsr vote
    txa
    sec
    sbc #LETTER_A
    rts

; What matters now, as in `mind` (rpg/tale.py).
cards:
    ldx #0
    stx knows
    lda #C_PART
    clc
    adc part
    jsr card
    lda #C_TURN
    clc
    adc turn
    jsr card
    lda turn
    bne :+
    jmp @bag
:   ldx who
    cpx #WOLF
    bne :+
    lda #C_MUTE
    jsr card
:   lda part
    cmp #P_THEFT
    bne :+
    lda #C_LOST
    clc
    adc lost
    jsr card
:   lda part
    cmp #P_YOU
    bne :+
    jsr @hero
:   lda turn
    cmp #SAY
    beq @say
    lda who
    bmi :+
    clc
    adc #C_WHO
    jsr card
:   jsr @truth
    lda turn
    cmp #WELL
    bne :+
    lda reward
    bmi :+
    clc
    adc #C_REWARD
    jsr card
:   rts

@say:
    lda part
    cmp #P_AFTER
    beq @back
    cmp #P_ENDS
    bcs @truth
    cmp #P_EVENTS
    bcc @done
    cmp #P_TROUBLES + TROUBLES
    bcs @done
    jsr @hero                   ; something may come to his mind first
    lda facts + X_KNOWS
    beq @back
    jsr @truth
@back:                          ; he looks back
    ldx #PEOPLE - 1
@friend:
    lda friends,x
    beq :+
    txa
    clc
    adc #C_FRIEND
    jsr card
:   dex
    bpl @friend
    lda cold
    beq :+
    lda #C_COLD
    jsr card
:   lda innocent
    beq :+
    lda #C_SUSPECT
    jsr card
:   lda hearts
    cmp #WEARY + 1
    bcs :+
    lda #C_HURT
    jsr card
:   lda thing
    bpl @bag
    lda giver
    bmi @bag
    ldy promised
    lda facts,y
    beq :+
    lda #C_OWES - C_PROMISE
:   clc
    adc #C_PROMISE
    jsr card
@bag:
    ldx #ITEMS - 1
@item:
    lda facts,x
    beq :+
    txa
    clc
    adc #C_HAS
    jsr card
:   dex
    bpl @item
@done:
    rts
@truth:
    lda facts + X_KNOWS
    beq :+
    lda #C_KNOWS
    jsr card
:   lda #C_SECRET
    clc
    adc secret
    bne card                    ; always
@hero:
    lda #C_HERO
    clc
    adc hero
card:                           ; A = card. Keeps X.
    ldy knows
    cpy #MOST
    bcs :+
    sta known,y
    inc knows
:   rts

; ---------------------------------------------------------------- writing
start_text:
    lda #0
    sta word_len
    sta col
    sta text_line
    sta stopped
    lda #1
    sta gap
    sta capital
    ldx to_row
    bne :+
    sta texting
:   rts

; X:A = a line of the program's own; after another one if there is one in the box.
fixed:
    sta src
    stx src+1
    lda #0
    sta to_row
    lda texting
    bne :+
    jsr start_text
    jmp spell
:   ldx #SPACE
    jsr letter
; The symbols at src, up to $FF.
spell:
    ldy #0
:   lda (src),y
    cmp #NONE
    beq :+
    sty at
    tax
    jsr letter
    ldy at
    iny
    bne :-                      ; always
:   rts

; X = symbol, as he says it. Where no space can be, one begins a name; the letter after it says
; which kind, and here the name itself is written.
letter:
    cpx #SPACE
    bne @no_space
    ldy gap
    inc gap
    tya
    beq @space
    rts
@no_space:
    lda gap
    ldy #0
    sty gap
    cmp #2
    beq @name
    lda letters,x
    jmp put
@space:
    lda #' '
    jmp put
@name:
    ldy #NOTHING
    txa
    ldx #BLANK_KINDS - 1
:   cmp blank_symbols,x
    beq @kind
    dex
    bpl :-
    bmi @write                  ; always
@kind:
    ldy blank_says,x
    lda names,y
    ldy #NOTHING
    cmp #NONE
    beq @write
    adc blank_first,x           ; carry is clear
    tay
@write:
    lda name_lo,y
    sta ptr
    lda name_hi,y
    sta ptr+1
    ldy #0
:   lda (ptr),y
    beq :+
    sty temp
    jsr put
    ldy temp
    iny
    bne :-                      ; always
:   rts

; A = character. A sentence begins with a capital.
put:
    cmp #' '
    bne @letter
    ldy stopped
    beq @store
    sty capital
    bne @store                  ; always
@letter:
    ldy capital
    beq @end
    ldy #0
    sty capital
    cmp #'a'
    bcc @end
    cmp #'z' + 1
    bcs @end
    sbc #$1F                    ; carry is clear
@end:
    ldy #0
    cmp #'.'
    beq @stop
    cmp #'!'
    beq @stop
    cmp #'?'
    bne @store
@stop:
    iny
@store:
    sty stopped
    ldy to_row
    beq say
    ldy out
    sta row_buf+1,y
    inc out
    rts

; Words are shown when they are complete, so lines break between them.
say:
    cmp #' '
    beq flush
    ldy word_len
    sta word,y
    iny
    sty word_len
    cpy #TEXT_COLS              ; no real word is this long
    beq flush
    rts

flush:
    lda word_len
    beq @done
    lda thinking                ; the first word: what was in the box goes
    beq @place
    lda #0
    sta thinking
    jsr clear_text
@place:
    lda col
    beq @letters
    sec                         ; one for the space
    adc word_len
    cmp #TEXT_COLS + 1
    bcs @line
    lda #' '
    jsr putc
    inc col
    bne @letters                ; always
@line:
    lda #0
    sta col
    inc text_line
    lda text_line
    cmp #LINES
    bcs @page
    lda #NEWLINE
    jsr putc
    jmp @letters
@page:
    jsr wait_page
    lda #0
    sta text_line
@letters:
    ldy #0
:   lda word,y
    jsr putc
    iny
    cpy word_len
    bne :-
    tya
    clc
    adc col
    sta col
    lda #0
    sta word_len
@done:
    rts

; ---------------------------------------------------------------- the upper half
; X:A = text with a zero at its end, into an empty row_buf.
row_text:
    pha
    jsr row_start
    lda #0
    sta out
    pla
; The same, from `out`.
text_at:
    sta ptr
    stx ptr+1
    ldy #0
    ldx out
:   lda (ptr),y
    beq :+
    sta row_buf,x
    iny
    inx
    bne :-                      ; always
:   rts

; A = 0-99, right-aligned in columns Y and Y + 1 of row_buf.
number:
    ldx #' '
    cmp #10
    bcc @ones
    ldx #'0'
:   inx
    sbc #10                     ; carry is set
    cmp #10
    bcs :-
@ones:
    ora #'0'
    sta row_buf+1,y
    txa
    sta row_buf,y
    rts

; Hearts and gold, beside the hero.
status:
    lda alone
    bmi @none
    jsr row_start
    ldx #HUD_COLS
    stx row_len
    ldx #0
:   lda #HEART
    cpx hearts
    bcc :+
    lda #LOST_HEART
:   sta row_buf,x
    inx
    cpx #MOST_HEARTS
    bne :--
    lda #COIN
    sta row_buf+7
    lda gold
    ldy #8
    jsr number
    lda #<STATE_AT
    ldy #>STATE_AT
    jsr row_show
@none:
    rts

; ---------------------------------------------------------------- the bag
; In place of the menu: what you have, then your friends. Any button, and the menu is back.
bag:
    lda place
    bmi @no                     ; before the tale
    ldx #0                      ; 0: things, 3 in a row
    jsr list
    ldx #PEOPLE - 1
:   lda friends,x
    bne @friends
    dex
    bpl :-
    bmi @back                   ; always
@friends:
    ldx #1
    jsr list
@back:
    jsr clear_text
    ldx #0
:   jsr draw_option
    inx
    cpx menu_n
    bne :-
@no:
    rts

; X = 0: things, three in a row; X = 1: friends, two in a row, with a heart.
list:
    stx sign
    lda #0
    sta at
    sta symbol                  ; how many so far
    sta left                    ; row of the box
@row:
    jsr row_start
    lda #1
    sta out
@next:
    ldx at
    lda sign
    bne @friend
    cpx #ITEMS
    beq @last
    inc at
    lda facts,x
    beq @next
    ldy name_item_lo,x
    lda name_item_hi,x
    bne @write                  ; always
@friend:
    cpx #PEOPLE
    beq @last
    inc at
    lda friends,x
    beq @next
    ldy out
    lda #HEART
    sta row_buf,y
    inc out
    inc out
    ldy name_friend_lo,x
    lda name_friend_hi,x
@write:
    tax
    tya
    pha
    lda out
    sta limit
    pla
    jsr text_at
    inc symbol
    ldx sign
    lda limit
    clc
    adc list_step,x
    sta out
    cmp #ROW_COLS - 2
    bcc @next
    jsr @show
    jmp @row
@last:
    lda symbol                  ; no friends: this is not called
    bne :+
    lda #<T_EMPTY
    ldx #>T_EMPTY
    jsr row_text
:   jsr @show
:   lda left                    ; the rest of the box is empty
    cmp #LINES
    bcs @wait
    jsr row_start
    jsr @show
    jmp :-
@wait:
    jsr row_start               ; the last row is drawn
    lda #0
    sta pressed
    inc waiting
:   lda pressed
    beq :-
    lda #0
    sta pressed
    sta waiting
    rts
@show:
    ldx left
    inc left
    cpx #LINES
    bcs :+
    jmp show_line
:   rts

.rodata
bag_buttons: .byte <(BTN_B << 1)
list_step:   .byte 8, 10
kind_lo: .byte <(gifts-1), <(hearts_up-1), <(hearts_down-1), <(gold_up-1), <(gold_down-1), <(used-1), <(deed-1), <(the_end-1), <(road-1)
kind_hi: .byte >(gifts-1), >(hearts_up-1), >(hearts_down-1), >(gold_up-1), >(gold_down-1), >(used-1), >(deed-1), >(the_end-1), >(road-1)
line_at_lo: .byte <ROW0, <ROW1, <ROW2, <ROW3
line_at_hi: .byte >ROW0, >ROW1, >ROW2, >ROW3
place_bit: .byte 1, 2, 4, 8, 16, 32
faces: .byte 7, 16, 3, 12, 19, 5, 14, 9, 18, 2, 11, 20, 6, 15, 1, 10, 17, 4, 13, 8, 19, 5, 14, 9, 2
.include "data.inc"
