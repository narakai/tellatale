; The conversation: the menu of questions, the keyboard, and his replies.
;
; He starts thinking before he is asked. While a question sits under the cursor, or is
; being typed, its letters already go through the network (`ahead_step`). Moving on throws
; that away: the state goes back to what it was after his last reply.

.include "nes.inc"
.include "net.inc"
.include "talk.inc"

.export talk
.import feed, think, pick, forget, listen, remember, recall, random, hurry, known
.import putc, stir, clear_text, wait_page
.import row_buf, row_line, row_req, thinking
.importzp pressed, frame, ptr

NEWLINE   = $0A
COLS      = 24
LINES     = 4
ASK_MAX   = 22
MAX_REPLY = 96
MEMORY    = 4                   ; exchanges he can follow: he never practised longer talks

.zeropage
ptr2:      .res 2

.bss
story:     .res 4               ; the card of each deal, 0-2
stage:     .res 1               ; 0 locked, 1 key found, 2 open
topic:     .res 1               ; what the last question was about
turns:     .res 1               ; exchanges since he last forgot
asked:     .res ASK_MAX + 2     ; the question in ASCII
asked_len: .res 1
heard:     .res 1               ; nonzero: the key has come up
fresh:     .res 1               ; nonzero: this question starts from an empty mind
fed_len:   .res 1               ; letters of the question already in the state
limit:     .res 1               ; symbols that may go in now
row:       .res 1               ; menu cursor
row_ask:   .res LINES           ; question on each menu row
row_topic: .res LINES
key_x:     .res 1
key_y:     .res 1
word:      .res COLS
word_len:  .res 1
col:       .res 1               ; where the next word goes
text_line: .res 1
capital:   .res 1               ; nonzero: the next letter starts a sentence
spoken:    .res 1               ; letters left in this reply
temp:      .res 1
temp2:     .res 1
expand_to: .res 1
expand_word: .res 1
spare:     .res ASK_MAX + 2     ; a question to compare with

.code
; Deal a story and talk until he is told goodbye with the door open.
talk:
    ldx #3
@deal:
    txa
    pha
@again:
    jsr random
    and #3
    cmp #3
    beq @again
    sta temp
    pla
    tax
    lda temp
    sta story,x
    dex
    bpl @deal
    lda #0
    sta stage
    sta heard
    sta turns
    lda #T_GREET
    sta topic
    jsr forget
    jsr remember
@exchange:
    jsr menu
    jsr reply
    inc turns
    lda stage                   ; "goodbye" outside ends the game
    cmp #2
    bne @move
    lda topic
    cmp #T_BYE
    beq @end
@move:
    jsr advance
    jmp @exchange
@end:
    rts

; Finding the key and opening the door happen in the conversation. Once the key, the friend
; who has it or the stairs to him have come up, the menu may guess where the key is.
advance:
    lda topic
    cmp #T_KEY
    bcc :+
    cmp #T_STAIRS + 1
    bcs :+
    inc heard
:
    ldx stage
    beq @locked
    dex
    bne @done
    cmp #T_BEHIND
    beq @next
@done:
    rts
@locked:
    cmp #T_FOUND
    bne @done
@next:
    inc stage
    rts

; The story he has in mind: card c of deal d is number 3d + c, then the stage.
tell:
    ldx #CARDS - 1
    lda stage
    clc
    adc #3 * (CARDS - 1)
    sta known + CARDS - 1
@card:
    dex
    stx temp
    txa
    asl
    adc temp                    ; carry is clear
    adc story,x
    sta known,x
    cpx #0
    bne @card
    lda #$FF                    ; the subject is for take_row to say
    sta known + CARDS
    rts

; ---------------------------------------------------------------- menu
; Returns with the question in `asked`, partly or fully heard.
menu:
    jsr tell
    lda #0
    sta row
    jsr offer
@draw:
    ldx #0
@rows:
    jsr draw_row
    inx
    cpx #LINES
    bne @rows
    jsr take_row
@wait:
    lda pressed
    bne @press
    jsr ahead_step
    jmp @wait
@press:
    ldx #0
    stx pressed
    ldx row
    lsr                         ; right
    bcs @others
    lsr                         ; left
    bcs @others
    lsr                         ; down
    bcs @down
    lsr                         ; up
    bcs @up
    and #(BTN_A | BTN_START) >> 4
    beq @wait
    cpx #LINES - 1
    beq @type
    jmp chosen
@others:
    jsr offer
    jmp @draw
@down:
    inx
    cpx #LINES
    bne @move
    ldx #0
    beq @move                   ; always
@up:
    dex
    bpl @move
    ldx #LINES - 1
@move:
    lda row
    stx row
    tax
    jsr draw_row                ; without the cursor
    ldx row
    jsr draw_row
    jsr take_row
    jmp @wait
@type:
    jsr keyboard
    bcs @draw                   ; changed his mind
    rts

; Pick what is on offer: two questions that follow from the last one, and "why?" or
; "tell me more" (or a third question if nothing was said yet).
offer:
    jsr random
    and #3
    cmp #3
    beq offer
    tax                         ; where to start in the list of next topics
    ldy #0
@next:
    stx temp
    jsr next_topic
    sta row_topic,y
    ldx temp
    inx
    cpx #3
    bne :+
    ldx #0
:   iny
    cpy #3
    bne @next
    jsr random                  ; every other time, one that moves the story on
    bmi @side
    and #3
    sta temp
    lda stage
    asl
    asl
    ora temp
    tax
    lda ahead,x
    cmp row_topic
    beq @side
    cmp row_topic+1
    beq @side
    cmp row_topic+2
    beq @side
    sta row_topic+1
@side:
    lda turns
    beq @questions
    jsr random
    and #1
    clc
    adc #T_WHY                  ; or T_MORE
    sta row_topic+2
@questions:
    ldx #2                      ; nothing that gives the story away
@early:
    lda stage
    bne @many
    lda row_topic,x
    cmp #T_BEHIND
    bne :+
    lda #T_DOOR
:   cmp #T_FOUND
    bne :+
    ldy heard
    bne :+
    lda #T_KEY
:   sta row_topic,x
    dex
    bpl @early
@many:
    ldy #2
@one:
    jsr random
    ldx row_topic,y
    sta temp
    lda topic_first+1,x
    sec
    sbc topic_first,x
    sta temp2                   ; how many there are
    lda temp
@mod:
    cmp temp2
    bcc :+
    sbc temp2
    bcs @mod                    ; always
:   adc topic_first,x           ; carry is clear
    sta row_ask,y
    dey
    bpl @one
    lda row_ask                 ; the same question twice: deal again
    cmp row_ask+1
    beq @twice
    cmp row_ask+2
    beq @twice
    lda row_ask+1
    cmp row_ask+2
    beq @twice
    rts
@twice:
    jmp offer
.assert T_MORE = T_WHY + 1, error

; X = 0-2: the topic that follows the current one.
next_topic:
    stx temp2
    ldx topic
    lda temp2
    beq @first
    cmp #1
    beq @second
    lda topic_next2,x
    rts
@second:
    lda topic_next1,x
    rts
@first:
    lda topic_next0,x
    rts

; Draw menu row X. Preserves X.
draw_row:
    jsr row_start
    cpx row
    bne :+
    lda #'>'
    sta row_buf
:   txa
    pha
    cpx #LINES - 1
    beq @own
    lda row_ask,x
    tay
    lda #<(row_buf + 2)
    ldx #>(row_buf + 2)
    jsr expand
    jmp @show
@own:
    ldx #own_end - own_words - 1
:   lda own_words,x
    sta row_buf+2,x
    dex
    bpl :-
@show:
    lda row_buf+2
    jsr upper
    sta row_buf+2
    pla
    tax
    ; fall through

; Put row_buf on line X of the box. Preserves X.
row_show:
    stx row_line
    inc row_req
    rts

; Wait until row_buf is free, then blank it. Preserves X.
row_start:
    lda row_req
    bne row_start
    ldy #COLS - 1
    lda #' '
:   sta row_buf,y
    dey
    bpl :-
    rts

; Y = question, A/X = where to write it. Returns its length in Y. Writes no zero.
expand:
    sta ptr2
    stx ptr2+1
    lda ask_lo,y
    sta ptr
    lda ask_hi,y
    sta ptr+1
    ldy #0
    sty expand_to
@letter:
    ldy #0
    lda (ptr),y
    beq @end
    bmi @word
    jsr @put
@advance:
    inc ptr
    bne @letter
    inc ptr+1
    bne @letter                 ; always
@end:
    ldy expand_to
    rts
@word:
    and #$7F
    tax
    asl
    stx expand_word
    adc expand_word             ; slot * 3, carry clear
    ldy slot_deal,x
    adc story,y
    tax
    lda ptr
    pha
    lda ptr+1
    pha
    lda word_lo,x
    sta ptr
    lda word_hi,x
    sta ptr+1
@copy:
    ldy #0
    lda (ptr),y
    beq @back
    jsr @put
    inc ptr
    bne @copy
    inc ptr+1
    bne @copy                   ; always
@back:
    pla
    sta ptr+1
    pla
    sta ptr
    jmp @advance
@put:
    ldy expand_to
    sta (ptr2),y
    inc expand_to
    rts

; The question under the cursor becomes the one he listens to.
take_row:
    ldx row
    cpx #LINES - 1
    bne :+
    lda #0                      ; "my own words": nothing yet
    sta asked_len
    beq @topicless              ; always
:   ldy row_ask,x
    lda #<asked
    ldx #>asked
    jsr expand
    sty asked_len
    ldx row
    ldy #0
    lda row_topic,x
    cmp #TOPICS
    bcc @fresh                  ; a new subject: he does best with a clear head
@topicless:
    ldy turns                   ; the same subject, if there has been one
    beq :+
    ldy topic
    iny
:
    lda turns
    cmp #MEMORY
    bcs @fresh
    lda #0
    beq @set                    ; always
@fresh:
    lda #1
@set:
    sta fresh
    cpy known + CARDS
    beq :+
    sty known + CARDS
    jsr listen
:
    lda asked_len
    beq :+
    clc
    adc #BEATS
:   sta limit
    ; fall through

; Back to the state before this question.
restart:
    lda #0
    sta fed_len
    lda fresh
    beq :+
    jmp forget
:   jmp recall

chosen:
    ldx row
    lda row_topic,x
    cmp #TOPICS
    bcs :+                      ; "why?" stays on the subject
    sta topic
:   ; fall through

; Leave only the question on screen while he finishes hearing it.
echo:
    ldx #0
    jsr row_start
    jsr show_asked
@blank:
    inx
    jsr row_start
    jsr row_show
    cpx #LINES - 1
    bne @blank
    rts

; ---------------------------------------------------------------- hearing
; Feed one more letter, if any may go in. A button cuts it short; nothing is lost.
ahead_step:
    lda fed_len
    cmp limit
    bcs @idle
    inc hurry
    jsr hear
    lda #0
    sta hurry
@idle:
    rts

; Feed letter number fed_len of the question. After the last one come the beats: newlines,
; which let him settle on what he heard, in case it ended in a slip.
hear:
    ldx fed_len
    lda #0
    cpx asked_len
    bcs :+
    jsr letter_at
:   tax
    jsr feed
    bcs :+
    inc fed_len
:   rts

; Symbol of letter X of the question. May change X. An i alone is I: its neighbours tell.
letter_at:
    lda asked,x
    cmp #'i'
    bne symbol_of
    cpx #0
    beq @right
    lda asked-1,x
    jsr is_letter
    bcs @small
@right:
    inx
    cpx asked_len
    beq @big                    ; last one
    lda asked,x
    jsr is_letter
    bcs @small
@big:
    lda #'I'
    bne symbol_of               ; always
@small:
    lda #'i'
; A = ASCII -> symbol number, also in Y. Preserves X. Names come with a capital.
symbol_of:
    cmp #'A'
    bcc :+
    cmp #'I'
    beq :+
    ora #$20
:   ldy #LETTERS - 1
:   cmp letters,y
    beq :+
    dey
    bne :-
:   tya
    rts
LETTERS = 34

; Carry set if A is a small letter.
is_letter:
    cmp #'a'
    bcc :+
    cmp #'z' + 1
    bcs @no
    sec
:   rts
@no:
    clc
    rts

upper:
    jsr is_letter
    bcc :+
    sbc #$20                    ; carry is set
:   rts

; ---------------------------------------------------------------- reply
reply:
    jsr stir
    inc thinking                ; he shuts his eyes
    lda fresh
    beq :+
    lda #0
    sta turns
:
    lda asked_len
    clc
    adc #BEATS
    sta limit
@hear:
    lda fed_len
    cmp limit
    bcs @heard
    jsr hear
    jmp @hear
@heard:
    jsr think
    lda #0
    sta word_len
    sta col
    sta text_line
    lda #1
    sta capital
    lda #MAX_REPLY
    sta spoken
@speak:
    jsr pick
    lda letters,x
    jsr say
    ldx best_sym
    jsr feed
    lda sym
    beq @end
    dec spoken
    bne @speak
    lda #NEWLINE
    jsr say
@end:
    jsr remember
    lda thinking                ; not a word?
    beq :+
    dec thinking
    jsr clear_text
:   jmp wait_page

; A = letter. Words are shown when they are complete, so lines break between them.
say:
    cmp #' '
    beq flush
    cmp #NEWLINE
    beq flush
    ldy capital
    beq @store
    jsr is_letter
    bcc @store
    sbc #$20
    ldy #0
    sty capital
@store:
    cmp #'I'                    ; I starts a sentence as well as any
    bne :+
    ldy #0
    sty capital
:   cmp #'.'
    beq @stop
    cmp #'!'
    beq @stop
    cmp #'?'
    bne @put
@stop:
    ldy #1
    sty capital
@put:
    ldy word_len
    sta word,y
    iny
    sty word_len
    cpy #COLS                   ; no real word is this long
    beq flush
    rts

flush:
    lda word_len
    beq @done
    jsr name
    lda thinking                ; first word: eyes open, question gone
    beq @place
    dec thinking
    jsr clear_text
@place:
    lda col
    beq @letters
    sec                         ; one for the space
    adc word_len
    cmp #COLS + 1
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

; If the word is a name, give it its capital. "pip's" and "pip." count too.
name:
    ldy #NAMES - 1
@try:
    sty temp
    lda name_lo,y
    sta ptr
    lda name_hi,y
    sta ptr+1
    ldy #0
@letter:
    lda (ptr),y
    beq @end
    cpy word_len
    beq @next
    eor word,y
    and #$DF                    ; either case
    bne @next
    iny
    bne @letter                 ; always
@end:
    cpy word_len
    beq @found
    lda word,y
    jsr is_letter
    bcs @next                   ; only the start of a longer word
@found:
    lda word
    and #$DF
    sta word
    rts
@next:
    ldy temp
    dey
    bpl @try
    rts

; ---------------------------------------------------------------- keyboard
; Returns carry set if the player went back to the menu.
KEYS = 12                       ; per row, two columns each
ASK_KEY = 9                     ; the last three keys of the last row are one

keyboard:
    lda #0
    sta key_x
    sta key_y
    sta asked_len
    jsr set_limit
    jsr draw_typed
    ldx #1
:   jsr draw_keys
    inx
    cpx #LINES
    bne :-
@wait:
    lda pressed
    bne @press
    jsr ahead_step
    jmp @wait
@press:
    ldx #0
    stx pressed
    asl
    bcs @key
    asl
    bcs @delete
    asl
    bcs @back                   ; select
    asl
    bcs @ask                    ; start
    jsr move_key
    jmp @wait
@back:
    sec
    rts
@key:
    jsr key_index
    lda keys,x
    cmp #'<'
    beq @delete
    cmp #'_'
    bne :+
    lda #' '
:   ldy key_y
    cpy #2
    bne @type
    ldy key_x
    cpy #ASK_KEY
    bcs @ask
@type:
    ldy asked_len
    cpy #ASK_MAX
    bcs @wait
    cpy #0                      ; no use starting with a space
    bne :+
    cmp #' '
    beq @wait
:   sta asked,y
    inc asked_len
@changed:
    jsr set_limit
    jsr draw_typed
    jmp @wait
@delete:
    lda asked_len
    beq @back
    dec asked_len
    jmp @changed
@ask:
    lda asked_len
    beq @wait
    jsr recognise
    jsr echo
    clc
    rts

; How much of the typed question can no longer change: all but its last letter, because
; an i there may yet become a word. If more than that was heard, start over.
set_limit:
    lda asked_len
    beq :+
    sec
    sbc #1
:   sta limit
    cmp fed_len
    bcs @fine
    adc #1                      ; carry is clear: one letter more is fine, if not an i
    cmp fed_len
    bcc @over
    ldx asked_len
    beq @over
    lda asked-1,x
    cmp #'i'
    bne @fine
@over:
    jmp restart
@fine:
    rts

; A = direction bits, shifted left by 4.
move_key:
    ldx key_y
    ldy key_x
    asl
    bcs @up
    asl
    bcs @down
    asl
    bcs @left
    asl
    bcs @right
    rts
@up:
    dex
    bpl @row
    ldx #2
    bne @row                    ; always
@down:
    inx
    cpx #3
    bcc @row
    ldx #0
@row:
    lda key_y
    stx key_y
    tax
    inx
    jsr draw_keys               ; the row the cursor leaves
    ldx key_y
    cpx #2
    bne @draw
    lda key_x
    cmp #ASK_KEY
    bcc @draw
    lda #ASK_KEY
    sta key_x
@draw:
    ldx key_y
    inx
    jmp draw_keys
@left:
    dey
    bpl @column
    ldy #KEYS - 1
    cpx #2
    bne @column
    ldy #ASK_KEY
    bne @column                 ; always
@right:
    iny
    cpx #2
    bne :+
    cpy #ASK_KEY + 1
    bcs @wrap
:   cpy #KEYS
    bcc @column
@wrap:
    ldy #0
@column:
    sty key_x
    jmp @draw

; X = key_y * 12 + key_x
key_index:
    ldy key_y
    lda key_rows,y
    clc
    adc key_x
    tax
    rts

; Draw key row on line X (1-3), with the cursor if it is there. Preserves X.
draw_keys:
    jsr row_start
    stx temp
    lda key_rows-1,x
    tax
    ldy #1
:   lda keys,x
    sta row_buf,y
    inx
    iny
    iny
    cpy #COLS + 1
    bne :-
    ldx temp
    cpx #LINES - 1
    bne :+
    lda #'a'                    ; "ask" as a word
    sta row_buf+ASK_KEY*2+1
    lda #'s'
    sta row_buf+ASK_KEY*2+2
    lda #'k'
    sta row_buf+ASK_KEY*2+3
    lda #' '
    sta row_buf+ASK_KEY*2+5
:   dex
    cpx key_y
    bne :+
    lda key_x
    asl
    tay
    lda #'>'
    sta row_buf,y
:   inx
    jmp row_show

; The typed line, with a mark where the next letter goes.
draw_typed:
    ldx #0
    jsr row_start
    ldy asked_len
    lda #'_'
    sta row_buf,y
    ; fall through

; The question as he hears it, on line 0. Needs a blank row_buf. Returns X = 0.
show_asked:
    ldx asked_len
    beq @show
@letter:
    dex
    stx temp
    lda asked,x
    cmp #'i'
    bne :+
    jsr letter_at
    lda letters,y
    ldx temp
:   sta row_buf,x
    cpx #0
    bne @letter
    lda row_buf
    jsr upper
    sta row_buf
@show:
    jmp row_show

; Is it one of the ready-made questions? Then the story knows what was asked.
recognise:
    ldx asked_len
@trim:
    lda asked-1,x
    cmp #' '
    bne @search
    dex
    bne @trim
@search:
    stx asked_len
    cpx fed_len                 ; he has heard spaces that are gone now?
    bcs :+
    jsr restart
:
    ldy #0
@question:
    sty temp
    lda #<spare
    ldx #>spare
    jsr expand
    lda spare-1,y               ; forgive a missing question mark
    cmp #'?'
    bne :+
    dey
:   sty temp2
    ldy asked_len
    lda asked-1,y
    cmp #'?'
    bne :+
    dey
:   cpy temp2
    bne @no
@compare:
    lda spare-1,y
    ora #$20                    ; I or i
    cmp asked-1,y               ; typed: small letters only
    bne @no
    dey
    bne @compare
    ldx #0                      ; the topic whose questions include this one
:   inx
    lda temp
    cmp topic_first,x
    bcs :-
    dex
    cpx #TOPICS
    bcs @done                   ; why? or more: same subject
    stx topic
@done:
    rts
@no:
    ldy temp
    iny
    cpy #QUESTIONS
    bne @question
    lda #T_UNKNOWN
    sta topic
    rts

.rodata
own_words: .byte "in my own words..."
own_end:
key_rows:  .byte 0, 12, 24
keys:      .byte "abcdefghijkl"
           .byte "mnopqrstuvwx"
           .byte "yz'?,.!_<ask"
