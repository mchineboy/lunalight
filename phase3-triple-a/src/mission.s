; Missions and the ending for Lunalight. Linked at $9400 (tools/mission.cfg), above the
; title song and below BASIC's strings; line 840 collects those every round.
;
;   $9400 / 37888  card     print the mission's card on a clear screen
;   $9403 / 37891  ground   draw the level: by night if the mission says so, with one pad
;                           marked if it asks for one
;   $9406 / 37894  dawn     spread daylight over the ground, outwards from sprite 0
;   $9409 / 37897  finale   over the title picture: light the beacons, fly the crew home,
;                           and return when the player presses F7 or fire
;   $940C / 37900  mission  in: 1-6, or 0 for none (the demo, and after the ending)
;   $940D / 37901  target   out: the marked pad, 1-5, or 0 if any will do
;   $940E          tick     called by src/dials.s in every pass of the flight loop
;
; BASIC keeps the rules of the missions; see docs/missions.md.

.setcpu "6502"

.segment "LOADADDR"
    .word entry

.segment "CODE"

SCREEN   = $8400
COLOURS  = $D800
terrain  = $7100               ; src/terrain.s, and the next three
level    = $7103
padh     = $7106
padc     = $710B
cavern   = $7A20               ; src/cavern.s
setrow   = $7583               ; row A: point $FB at the screen and $FD at its colours
ROCK_COL  = $8F60              ; see tools/make-title-charset.py
SLOPE     = $8F68
SLOPE_COL = $8F70
jiffy    = $A2
row_zp   = $FB
col_zp   = $FD

; The title picture's half of the finale.
bitmap   = $E000
lamp_row = 14
pointers = $FFF8
lander_from = $AEC0            ; the small lander, sprite slot 187
lander_to   = $FBC0            ; the last free sprite slot below the picture's colours
first_shape = ($F900 - $C000) / 64

entry:
    jmp card
    jmp ground
    jmp dawn
    jmp finale
mission: .byte 0
target:  .byte 0

; ------------------------------------------------------------------- marked pad ---
; $940E. Blink the marked pad, eight jiffies white and eight dark. This runs inside the
; dashboard's fixed time, so it costs the flight loop nothing.
tick:
    ldx target
    beq @none
    lda jiffy
    and #8
    cmp blink
    beq @none
    sta blink
    tay
    beq @dark
    ldy #1
@dark:
    sty shade
    lda #25
    sec
    sbc padh-1,x
    stx keep
    jsr setrow
    ldx keep
    ldy padc-1,x
    ldx #4
    lda shade
@cell:
    sta (col_zp),y
    iny
    dex
    bne @cell
@none:
    rts

; ----------------------------------------------------------------------- ground ---
ground:
    jsr is_night
    bne @day
    ldx #7                     ; only the outline of the ground, in dark grey
@keep:
    lda ROCK_COL,x
    sta day_rock,x
    lda SLOPE_COL,x
    sta day_slope,x
    dex
    bpl @keep
    ldx #7
@dim:
    lda night_rock,x
    sta ROCK_COL,x
    lda #11
    sta SLOPE_COL,x
    dex
    bpl @dim
    jsr @day
    jmp daylight
@day:
    jsr terrain
    jsr cavern

; Mark a pad: 0 none, 1 the first open one from a random start, 2 the refuelling pad.
    lda #0
    sta target
    sta blink
    lda mission
    beq @done
    ldx level
    cpx #19
    bcs @done
    lda wanted-1,x
    beq @done
    cmp #2
    beq @low
    lda jiffy
@start:
    cmp #5
    bcc @open
    sbc #5
    bcs @start                 ; always
@open:
    tax
@next:
    lda padh,x
    cmp #5                     ; dropped pads are 0, refuelling pads 3 or 4
    bcs @mark
    inx
    cpx #5
    bne @next
    ldx #0
    beq @next                  ; always: pads 1 and 3 are high on every level
@low:
    ldx #0
@try:
    lda padh,x
    beq @skip
    cmp #5
    bcc @mark
@skip:
    inx
    cpx #5
    bne @try
    rts
@mark:
    inx
    stx target
@done:
    rts

; Zero flag set if this mission flies by night.
is_night:
    lda mission
    cmp #3
    beq @yes
    cmp #6
@yes:
    rts

daylight:
    ldx #7
@back:
    lda day_rock,x
    sta ROCK_COL,x
    lda day_slope,x
    sta SLOPE_COL,x
    dex
    bpl @back
    rts

; ------------------------------------------------------------------------- dawn ---
dawn:
    lda $D000                  ; the column under the lander's middle
    sec
    sbc #12
    sta keep
    lda $D010
    and #1
    sbc #0                     ; carry clear if the low byte borrowed
    lsr a
    lda keep
    ror a
    lsr a
    lsr a
    sta centre
    lda #0
    sta distance
@ring:
    lda centre
    clc
    adc distance
    jsr light_column
    lda centre
    sec
    sbc distance
    jsr light_column
    lda jiffy
    clc
    adc #2
@wait:
    cmp jiffy
    bne @wait
    inc distance
    lda distance
    cmp #40
    bne @ring
    rts

; Give column A its daylight colours, from the glyphs that are on the screen.
light_column:
    cmp #40
    bcs @out
    sta column
    lda #9                     ; the first row that can hold ground
    sta row
@cell:
    lda row
    jsr setrow
    ldy column
    lda (row_zp),y
    cmp #192
    bcc @next                  ; empty, or part of a pad
    ldx #1
    cmp #251                   ; a crater, or the underside of a roof
    bcs @rock
    cmp #220
    bcs @slope
    sbc #191                   ; carry is clear: 192-219 are four for each depth
    lsr a
    lsr a
    tax
    inx
@rock:
    lda ROCK_COL,x
    bne @set                   ; always
@slope:
    ldx #5
@find:
    cmp SLOPE,x
    bcs @found                 ; the table rises, and +1 or +2 belong to the same slope
    dex
    bne @find
@found:
    lda SLOPE_COL,x
@set:
    sta (col_zp),y
@next:
    inc row
    lda row
    cmp #24
    bne @cell
@out:
    rts

; ------------------------------------------------------------------------- text ---
card:
    ldx mission
    beq @none
    lda cards_low-1,x
    ldy cards_high-1,x
    jsr print
    lda mission
    ora #$30
    sta SCREEN+6*40+21         ; "mission n of 6"
@none:
    rts

; A/Y = text: row, column, colour, screen codes, 0; and so on until a row of 255.
print:
    sta read+1
    sty read+2
@line:
    jsr read
    bmi @end
    jsr setrow
    jsr read
    tay
    jsr read
    sta shade
@letter:
    jsr read
    beq @line
    sta (row_zp),y
    lda shade
    sta (col_zp),y
    iny
    bne @letter                ; always
@end:
    rts
read:
    lda $ffff
    inc read+1
    bne @same
    inc read+2
@same:
    cmp #0
    rts

; ----------------------------------------------------------------------- finale ---
finale:
    lda $01                    ; the small lander joins the picture's sprites; its shape
    pha                        ; is under the BASIC ROM
    and #$FE
    sta $01
    ldx #62
@shape:
    lda lander_from,x
    sta lander_to,x
    dex
    bpl @shape
    pla
    sta $01
    lda #first_shape + 11
    sta pointers
    lda #12
    sta $D027
    lda $D01C
    and #$FE
    sta $D01C
    lda #0
    sta lamps
    sta flight
    sta flight+1
    lda #60
    sta until

; One pass a frame, below the picture: the title's interrupt has just moved its own
; sprites, and this moves two of them again before the next frame shows them.
@frame:
    lda $D011
    bpl @frame
@same:
    lda $D011
    bmi @same
    lda flight                 ; half a pixel a frame, up and to the right
    clc
    adc #1
    sta flight
    bcc @low
    inc flight+1
@low:
    lda flight+1
    cmp #2
    bcc @flying
    lda #0                     ; out of sight for the rest of the scene
    beq @sprites
@flying:
    lsr a
    lda flight
    ror a                      ; 0-255
    sta keep
    clc
    adc #24
    sta $D000
    sta $D00E
    lda #0
    rol a
    sta shade
    lsr a
    ror a
    ora shade
    sta $D010
    lda keep
    lsr a
    lsr a
    sta keep
    lda #134
    sec
    sbc keep
    sta $D001
    sbc #14                    ; carry is set
    sta $D00F
    lda #%10000001
@sprites:
    sta keep
    lda $D015
    and #%00100000             ; keep the glint on the logo
    ora keep
    sta $D015

    dec until
    bne @keys
    lda #45
    sta until
    ldx lamps
    cpx #6
    bcs @keys
    jsr lamp
    inc lamps
@keys:
    lda $C5                    ; F7
    cmp #3
    beq @end
    lda lamps                  ; fire counts once every beacon is lit
    cmp #6
    bcc @again
    lda $DC00
    and #16
    beq @end
@again:
    jmp @frame
@end:
    rts

; Draw beacon X into the picture. The bitmap is under the KERNAL, so reading it needs the
; ROM out of the way; that is short enough for the split to wait.
lamp:
    lda lamp_columns,x
    sta keep
    asl a
    asl a
    asl a
    sta row_zp
    lda #0
    adc #0
    sta row_zp+1
    lda row_zp
    clc
    adc #<(bitmap + lamp_row*320)
    sta row_zp
    lda row_zp+1
    adc #>(bitmap + lamp_row*320)
    sta row_zp+1
    ldy #7
    sei
    lda $01
    pha
    lda #$35
    sta $01
@byte:
    lda (row_zp),y
    and lamp_mask,y
    ora lamp_shape,y
    sta (row_zp),y
    dey
    bpl @byte
    pla
    sta $01
    cli
    ldy keep
    lda #7
    sta COLOURS + lamp_row*40,y
    rts

; ----------------------------------------------------------------------- tables ---
;              level 1-3    4-6      7-9      10-12    13-15    16-18
wanted:     .byte 0,0,0,  1,1,1,   0,0,0,   1,1,1,   2,2,2,   1,2,2
night_rock: .byte 11,11,0,0,0,0,0,0

lamp_columns: .byte 3, 10, 16, 22, 31, 36
lamp_shape:   .byte %00000000, %00001100, %00111111, %00111111, %00001100, %00001100, %00001100, 0
lamp_mask:    .byte %11111111, %11110011, %11000000, %11000000, %11110011, %11110011, %11110011, 255

; Screen codes for lower-case letters.
.repeat 26, i
    .charmap 97+i, 1+i
.endrepeat

.macro line row, shade, text
    .byte row, (40 - .strlen(text)) / 2, shade, text, 0
.endmacro
.macro head title
    line 6, 14, "mission 0 of 6"
    line 8, 1, title
.endmacro
WHITE = 1
GREEN = 13
YELLOW = 7
GREY = 15

cards_low:  .byte <card1, <card2, <card3, <card4, <card5, <card6
cards_high: .byte >card1, >card2, >card3, >card4, >card5, >card6

card1:
    head "tranquility base"
    line 11, GREY, "night is falling on the moon."
    line 12, GREY, "the beacons are out, and six crew"
    line 13, GREY, "are stranded. find your feet first."
    line 16, YELLOW, "land on any pad, three times"
    .byte 255
card2:
    head "supply run"
    line 11, GREY, "the base needs its stores."
    line 12, GREY, "a full hold makes the engine thirsty."
    line 15, YELLOW, "land on the pad that blinks"
    line 18, GREEN, "full tank   one more lander"
    .byte 255
card3:
    head "the long night"
    line 11, GREY, "the sun is down. the ground is dark,"
    line 12, GREY, "and only the pads are lit."
    line 15, YELLOW, "light three beacons"
    line 18, GREEN, "full tank   one more lander"
    .byte 255
card4:
    head "stranded"
    line 11, GREY, "three crew wait by the pads that blink."
    line 12, GREY, "lift off with them, and rise gently"
    line 13, GREY, "under the command module to dock."
    line 15, YELLOW, "land, lift off, dock"
    line 18, GREEN, "full tank   one more lander"
    .byte 255
card5:
    head "deep rescue"
    line 11, GREY, "the other three took shelter"
    line 12, GREY, "in the caverns. mind the roof."
    line 15, YELLOW, "land, lift off, dock"
    line 18, GREEN, "full tank   one more lander"
    .byte 255
card6:
    head "lunalight"
    line 11, GREY, "one beacon is left, in the deepest"
    line 12, GREY, "cavern of the night side."
    line 13, GREY, "light it, and the whole moon shines."
    line 15, YELLOW, "two more pads, then the last beacon"
    line 18, GREEN, "full tank   one more lander"
    .byte 255

; ------------------------------------------------------------------- variables ---
blink:    .byte 0
shade:    .byte 0
keep:     .byte 0
centre:   .byte 0
distance: .byte 0
column:   .byte 0
row:      .byte 0
lamps:    .byte 0
until:    .byte 0
flight:   .word 0
day_rock:  .res 8
day_slope: .res 8
