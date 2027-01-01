; Lunar terrain generator and painter for Lunalight.
;
; Draws a whole level from the random table that src/rng.s refills: 26 stars, 40
; column heights, up to five landing pads, and the shaded rock. BASIC took about
; five seconds to do this. The ground is the same as the BASIC version drew from
; the same random bytes; tools/verify-terrain.py holds it to that.
;
; Fixed addresses for BASIC (canonical build only):
;
;   $7100 / 28928  terrain  build and draw one level
;   $7103 / 28931  level    in:  level number, 1-255
;   $7104 / 28932  used     out: random bytes consumed, low byte then high byte
;   $7106 / 28934  padh     out: height of pads 1-5, or 0 if this level drops it
;   $710B / 28939  padc     out: leftmost column of pads 1-5
;
; BASIC clears the screen first; cells with nothing in them are left alone.

.setcpu "6502"

.export setrow, level, padh, padc, heights

.segment "TERRAINADDR"
    .word entry

SCREEN    = $8400
COLOURS   = $D800
RANDOM    = $7C00               ; 1024 bytes; a level uses at most about 600
LOOKUP    = $8F40               ; see tools/make-title-charset.py

ROCK      = LOOKUP              ; four glyphs for each depth 0-7
ROCK_COL  = LOOKUP + 32         ; one colour for each depth 0-7
SLOPE     = LOOKUP + 40         ; crest glyph by slope; +1 is a steep lower half
SLOPE_COL = LOOKUP + 48
STAR_COL  = LOOKUP + 56

NUM_STARS    = 26
COLUMNS      = 40
BASE_ROW     = 25               ; a column of height h starts at row 25-h
STAR_SMALL   = 248
STAR_LARGE   = 250
CRATER       = 251
PAD_SURFACE  = 100

SCR = $FB                       ; free of BASIC and the KERNAL, as in rng.s
COL = $FD

.segment "TERRAIN"

entry:
    jmp terrain

level:  .byte 1
used:   .word 0
padh:   .res 5, 0
padc:   .res 5, 0
heights: .res COLUMNS, 0

terrain:
    lda #<RANDOM
    sta rndload+1
    lda #>RANDOM
    sta rndload+2

; ------------------------------------------------------------------ stars ---

    lda #NUM_STARS
    sta count
star:
    ldx #COLUMNS                ; the dashboard is drawn over any behind it
    jsr scaled
    sta column
    jsr rnd
    sta value
    and #$07                    ; rows 0-7: above the collision test
    jsr setrow
    ldx #STAR_SMALL
    lda value
    cmp #224
    bcc smallstar
    ldx #STAR_LARGE
smallstar:
    ldy column
    txa
    sta (SCR),y
    lda value
    lsr a
    lsr a
    lsr a
    and #$03
    tax
    lda STAR_COL,x
    sta (COL),y
    dec count
    bne star

; ----------------------------------------------------------------- heights ---
; Walk toward a random target height, one or two units a column, picking a new
; target every 3-7 columns.

    lda #3
    sta height
    lda #0
    sta run
    sta column
walk:
    lda run
    bne onway
    ldx #12
    jsr scaled
    clc
    adc #1
    sta target
    ldx #5
    jsr scaled
    clc
    adc #3
    sta run
    lda target
    cmp height
    bne onway
    lda #13
    sec
    sbc height
    sta target
onway:
    jsr rnd
    ldx #1
    cmp #64
    bcs onestep
    inx
onestep:
    stx step
    lda target
    cmp height
    beq keep
    bcc fall
    lda height
    clc
    adc step
    cmp #13
    bcc setheight
    lda #12
    bne setheight
fall:
    lda height
    sec
    sbc step
    beq floor
    bpl setheight
floor:
    lda #1
setheight:
    sta height
keep:
    ldx column
    lda height
    sta heights,x
    dec run
    inc column
    lda column
    cmp #COLUMNS
    bne walk

; Roughen single columns, more often at higher levels: chance (36+16*level)/256.

    ldx #0
    stx always
    lda level
    cmp #14
    bcc somerough
    inc always                  ; 36+16*14 is past 255
somerough:
    asl a
    asl a
    asl a
    asl a
    clc
    adc #36
    sta chance
rough:
    jsr rnd
    ldy always
    bne bump
    cmp chance
    bcs clamp
bump:
    and #$02
    beq dent
    inc heights,x
    bne clamp
dent:
    dec heights,x
clamp:
    lda heights,x
    cmp #2
    bcs notlow
    lda #2
notlow:
    cmp #13
    bcc nothigh
    lda #12
nothigh:
    sta heights,x
    inx
    cpx #COLUMNS
    bne rough

; -------------------------------------------------------------------- pads ---
; Five eight-column plots each hold one pad. A random rotation deals out the
; height bands: 1 and 3 high, 2 and 5 low, 4 middle. Band 4 goes at level 3 and
; band 5 at level 5, so a low pad for refuelling always remains.

    ldx #5
    jsr scaled
    sta order
    lda #0
    sta index
pad:
    ldx #3
    jsr scaled
    sta temp
    lda index
    asl a
    asl a
    asl a
    sec                         ; plot starts at 8*index+1
    adc temp
    ldx index
    sta padc,x
    sta first
    lda index
    clc
    adc order
    adc #1
    cmp #6
    bcc inrange
    sbc #5
inrange:
    cmp #4
    beq middle
    cmp #5
    beq lowlast
    cmp #2
    beq low
    lda #9
    bne quarter
middle:
    lda level
    cmp #3
    bcs drop
    lda #5
quarter:
    sta temp                    ; temp + 0..3
    jsr rnd
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    clc
    adc temp
    bne gotpad
drop:
    ldx index
    lda #0                      ; last, so the branch below sees zero
    sta padh,x
    beq nextpad
lowlast:
    lda level
    cmp #5
    bcs drop
low:
    jsr rnd
    and #$01
    clc
    adc #3
gotpad:
    sta height
    ldx index
    sta padh,x
    ldx first
    jsr flatten

    ldy #1                      ; shape one, then two columns on each side
shoulder:
    sty temp
    lda height
    cmp #9
    bcs downhill
    cmp #4
    bcc uphill
    tya                         ; middling pad: level, then one up
    lsr a
    clc
    adc height
    bne shaped
downhill:
    sbc temp                    ; carry is set
    bne shaped
uphill:
    tya
    asl a
    clc
    adc height
shaped:
    sta value
    lda first
    sec
    sbc temp
    bmi noleft
    tax
    lda value
    sta heights,x
noleft:
    lda first
    clc
    adc #3
    adc temp
    cmp #COLUMNS
    bcs noright
    tax
    lda value
    sta heights,x
noright:
    iny
    cpy #3
    bne shoulder
nextpad:
    inc index
    lda index
    cmp #5
    beq padsdone
    jmp pad
padsdone:

; The pad surface is the bottom pixel row of the cell above the rock, so the rock
; under a pad is one unit lower than the pad.

    ldy #4
lower:
    lda padh,y
    beq nolower
    ldx padc,y
    sec
    sbc #1
    jsr flatten
nolower:
    dey
    bpl lower

; Trim any column taller than both neighbours: no one-cell chimneys.

    ldx #1
trim:
    lda heights-1,x
    cmp heights+1,x
    bcs taller
    lda heights+1,x
taller:
    cmp heights,x
    bcs notrim
    sta heights,x
notrim:
    inx
    cpx #COLUMNS-1
    bne trim

; ------------------------------------------------------------------- paint ---
; slope: 0 level, 1/2 rising right (45 degrees / steep), 3/4 falling right,
; 5 peak.

    ldx #0
    stx column
paint:
    ldx column
    lda heights,x
    sta height
    lda #0
    sta slope
    cpx #0
    beq leftdone
    lda heights-1,x
    cmp height
    bcs leftdone
    adc #1                      ; carry is clear
    cmp height
    lda #1
    bcs setleft
    lda #2
setleft:
    sta slope
leftdone:
    cpx #COLUMNS-1
    beq rightdone
    lda heights+1,x
    cmp height
    bcs rightdone
    ldy slope
    bne peak
    adc #1                      ; carry is clear
    cmp height
    lda #3
    bcs setright
    lda #4
    bne setright
peak:
    lda #5
setright:
    sta slope
rightdone:

    lda #BASE_ROW
    sec
    sbc height
    jsr setrow
    ldy column
    ldx slope
    beq levelcrest
    lda SLOPE,x
    sta (SCR),y
    lda SLOPE_COL,x
    jmp crestcolour
levelcrest:
    jsr rnd
    and #$03
    tax
    lda ROCK,x
    sta (SCR),y
    lda ROCK_COL
crestcolour:
    sta (COL),y

    dec height                  ; now the depth of the bottom cell, at least 1
    lda #1
    sta depth
rock:
    jsr down
    jsr rnd
    and #$03
    sta temp
    lda depth
    cmp #7
    bcc shaded
    lda #7
shaded:
    sta value
    asl a
    asl a
    ora temp
    tax
    lda ROCK,x
    sta (SCR),y
    ldx value
    lda ROCK_COL,x
    sta (COL),y
    inc depth
    lda height
    cmp depth
    bcs rock

    jsr rnd                     ; a crater at depth 1-3 in 48 columns of 256
    cmp #48
    bcs nocrater
    lsr a
    lsr a
    lsr a
    lsr a
    clc
    adc #1
    sta temp
    lda height
    cmp temp
    bcc nocrater
    lda #BASE_ROW-1
    sec
    sbc height
    clc
    adc temp
    jsr setrow
    ldy column
    lda #CRATER
    sta (SCR),y
nocrater:

    lda slope                   ; a steep slope fills two cells
    cmp #2
    beq steep
    cmp #4
    bne nextcolumn
steep:
    lda #BASE_ROW
    sec
    sbc height
    jsr setrow
    ldy column
    ldx slope
    lda SLOPE,x
    clc
    adc #1
    sta (SCR),y
    lda SLOPE_COL,x
    sta (COL),y
nextcolumn:
    inc column
    lda column
    cmp #COLUMNS
    beq painted
    jmp paint
painted:

; --------------------------------------------------------------- pad tops ---

    ldx #4
    stx index
padtop:
    ldx index
    lda padh,x
    beq nopad
    lda #BASE_ROW
    sec
    sbc padh,x
    jsr setrow
    ldx index
    ldy padc,x
    ldx #0
surface:
    lda #PAD_SURFACE
    sta (SCR),y
    lda surfcol,x
    sta (COL),y
    iny
    inx
    cpx #4
    bne surface
    jsr down
    ldx index
    ldy padc,x
    ldx #0
trussrow:
    lda truss,x
    sta (SCR),y
    lda #12
    sta (COL),y
    iny
    inx
    cpx #4
    bne trussrow
nopad:
    dec index
    bpl padtop

    lda rndload+1
    sec
    sbc #<RANDOM
    sta used
    lda rndload+2
    sbc #>RANDOM
    sta used+1
    rts

; ----------------------------------------------------------------- helpers ---

; A = next random byte. Keeps X and Y. The flags describe the pointer, not A.
rnd:
rndload:
    lda RANDOM                  ; operand advances
    inc rndload+1
    bne rnddone
    inc rndload+2
rnddone:
    rts

; A = int(random byte * X / 256), that is 0 to X-1. Keeps Y.
scaled:
    stx factor
    jsr rnd
    sta value
    lda #0
    ldx #8
mulbit:
    lsr value
    bcc noadd
    clc
    adc factor
noadd:
    ror a
    dex
    bne mulbit
    rts

; Point SCR and COL at the start of row A. Changes A and X.
setrow:
    tax
    lda rowlo,x
    sta SCR
    sta COL
    lda rowhi,x
    sta SCR+1
    clc
    adc #>(COLOURS-SCREEN)
    sta COL+1
    rts

; Move SCR and COL down one row. Keeps X and Y.
down:
    lda SCR
    clc
    adc #COLUMNS
    sta SCR
    sta COL
    bcc downdone
    inc SCR+1
    inc COL+1
downdone:
    rts

; Set four columns from X to height A.
flatten:
    sta heights,x
    sta heights+1,x
    sta heights+2,x
    sta heights+3,x
    rts

surfcol: .byte 7, 5, 5, 7
truss:   .byte 229, 230, 230, 231

rowlo:
.repeat 25, row
    .byte <(SCREEN + row * COLUMNS)
.endrepeat
rowhi:
.repeat 25, row
    .byte >(SCREEN + row * COLUMNS)
.endrepeat

count:   .byte 0
column:  .byte 0
value:   .byte 0
factor:  .byte 0
height:  .byte 0
target:  .byte 0
run:     .byte 0
step:    .byte 0
always:  .byte 0
chance:  .byte 0
order:   .byte 0
index:   .byte 0
first:   .byte 0
temp:    .byte 0
slope:   .byte 0
depth:   .byte 0
