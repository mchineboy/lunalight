; Dashboard dials for Lunalight: fall speed, fuel and drift.
;
; Each dial is a 4 by 3 cell face from the character set (codes 64-99, drawn by
; tools/make-title-charset.py) with its reading and its name underneath. The needle
; is exclusive-ORed into the glyphs, so drawing it a second time removes it.
;
; Fixed addresses for BASIC (canonical build only):
;
;   $6500 / 25856  draw    put the dashboard on a fresh screen
;   $6503 / 25859  update  show the four values below
;   $6506 / 25862  vel     in: fall speed + 128, from -99 to 127
;   $6507 / 25863  horz    in: drift + 128, from -99 to 99
;   $6508 / 25864  fuel    in: 0-9999, low byte then high byte
;
; update always takes 2 * half_cycles, however much it had to draw. BASIC used to
; print these readings, and that printing was part of the flight loop's pace. The
; loop's pace is the game's speed, so a faster dashboard would speed up gravity.
; CIA 2 timer A does the timing; the KERNAL wants it only for RS-232.

.setcpu "6502"

.import burn
.export vel, fuel, magnitude, value

.segment "LOADADDR"
    .word entry

SCREEN  = $8400
COLOURS = $D800
GLYPHS  = $8A00                ; screen code 64
TIMER   = $DD04                ; CIA 2 timer A
TIMER_CONTROL = $DD0E
ALARM_TONE = $7581             ; src/cavern.s
PTR     = $FB                  ; free of BASIC and the KERNAL, as in rng.s

FIRST_CODE = 64
LEFT       = 28                ; the dashboard is columns 28-39 of rows 1-5
WIDTH      = 12
FACE       = 1*40 + LEFT
NUMBERS    = 4*40 + LEFT
NAMES      = 5*40 + LEFT
NEEDLE     = 12                ; bytes for one needle position
MAX_STEP   = 3                 ; positions a needle may move in one update

GREEN  = 13
YELLOW = 7
RED    = 10
WHITE  = 1
BLUE   = 14

; Two of these make one update; the timer cannot count the whole of it. Measured so
; that a flight loop takes as long as it did when BASIC printed the readings.
half_cycles = 35300

.segment "CODE"

entry:
    jmp draw
    jmp update
vel:    .byte 128
horz:   .byte 128
fuel:   .word 0

draw:
    ldx #WIDTH-1
    lda #FIRST_CODE + 3*(WIDTH-1)
    clc
cell:
    sta SCREEN+FACE,x           ; codes run down each column
    adc #1                      ; carry is clear: every sum below stays under 256
    sta SCREEN+FACE+40,x
    adc #1
    sta SCREEN+FACE+80,x
    sbc #4                      ; less 5, with the carry clear
    pha
    lda face_colours,x
    sta COLOURS+FACE,x
    lda face_colours+WIDTH,x
    sta COLOURS+FACE+40,x
    lda face_colours+2*WIDTH,x
    sta COLOURS+FACE+80,x
    lda #32
    sta SCREEN+NUMBERS,x
    lda names,x
    sta SCREEN+NAMES,x
    lda #BLUE
    sta COLOURS+NAMES,x
    pla
    clc
    dex
    bpl cell
    rts

update:
    jsr start_timer
    jsr burn                    ; src/fuel.s

; Fall speed: 0-6 one position each, then two to a position. Green is a speed
; that a landing survives.
    lda vel
    jsr magnitude
    ldy #GREEN
    lda minus
    bne vel_tint                ; climbing
    lda value
    cmp #3
    bcc vel_tint
    ldy #YELLOW
    cmp #6
    bcc vel_tint
    ldy #RED
vel_tint:
    sty tint
    lda minus
    bne vel_rest                ; climbing rests the needle on its stop
    lda value
    cmp #7
    bcc vel_aim
    adc #5                      ; carry is set: (v+6)/2
    lsr a
    cmp #25
    bcc vel_aim
    lda #24
    bne vel_aim
vel_rest:
    lda #0
vel_aim:
    sta target
    ldx #2
    ldy #3
    jsr number
    ldx #0
    jsr dial

; Drift: centre is zero. 1-4 one position each, then three to a position.
    lda horz
    jsr magnitude
    lda value
    ldy #GREEN
    cmp #1
    bcc horz_tint
    ldy #YELLOW
    cmp #3
    bcc horz_tint
    ldy #RED
horz_tint:
    sty tint
    cmp #5
    bcc horz_scaled
    adc #7                      ; carry is set: (h+8)/3
    ldx #0
    sec
third:
    inx
    sbc #3
    cmp #3
    bcs third
    txa
    cmp #12
    bcc horz_scaled
    lda #12
horz_scaled:
    ldx minus
    beq horz_right
    eor #$ff                    ; 12-h
    sec
    adc #12
    bcs horz_aim                ; always
horz_right:
    clc
    adc #12
horz_aim:
    sta target
    ldx #11
    ldy #3
    jsr number
    ldx #2
    jsr dial

; Fuel: a full tank of 1000 is 24 positions.
    lda #0
    sta minus
    lda fuel
    sta value
    lda fuel+1
    sta value+1
    ldy #RED
    cmp #0
    bne over_255
    lda value
    cmp #100
    bcc flash
    ldy #YELLOW
flash:
    lda ALARM_TONE              ; the reading flashes with the alarm
    and #$10
    bne fuel_tint
    ldy #WHITE
    bne fuel_tint
over_255:
    ldy #GREEN
    cmp #2
    bcs fuel_tint
    lda value
    cmp #<400
    bcs fuel_tint
    ldy #YELLOW
fuel_tint:
    sty tint
    lda value+1                 ; fuel/8 fits in a byte up to 2047
    lsr a
    sta target
    lda value
    ror a
    lsr target
    ror a
    lsr target
    ror a
    ldx #255
    sec
fifth:
    inx
    sbc #5
    bcs fifth
    cpx #25
    bcc fuel_aim
    ldx #24
fuel_aim:
    stx target
    ldx #7
    ldy #4
    jsr number
    ldx #1
    jsr dial

pace:
    lda TIMER_CONTROL           ; the start bit clears itself at zero
    lsr a
    bcs pace
    jsr start_timer
second_half:
    lda TIMER_CONTROL
    lsr a
    bcs second_half
    rts

start_timer:
    lda #<half_cycles
    sta TIMER
    lda #>half_cycles
    sta TIMER+1
    lda #$19                    ; load, run once
    sta TIMER_CONTROL
    rts

; A is a reading with 128 added. Leaves its size in value and its sign in minus.
magnitude:
    ldx #0
    stx value+1
    stx minus
    sec
    sbc #128
    bcs positive
    inc minus
    eor #$ff
    adc #1
positive:
    sta value
    rts

; Print value right-aligned: X is the last column, Y the width, in colour tint.
number:
    sty width
digit:
    lda #0
    ldy #16
divide:
    asl value
    rol value+1
    rol a
    cmp #10
    bcc no_ten
    sbc #10
    inc value
no_ten:
    dey
    bne divide
    ora #48
    jsr put
    beq printed
    lda value
    ora value+1
    bne digit
    lda minus
    beq blank
    lda #45
    bne sign
blank:
    lda #32
sign:
    jsr put
    bne blank
printed:
    rts

put:
    sta SCREEN+NUMBERS,x
    lda tint
    sta COLOURS+NUMBERS,x
    dex
    dec width
    rts

; Move the needle of dial X toward target.
dial:
    lda position,x
    bpl placed
    inc position,x              ; first use: lay the needle on its stop
    jsr flip
placed:
    lda target
    sec
    sbc position,x
    beq still
    bcc back
    cmp #MAX_STEP
    bcc stepped
    lda #MAX_STEP
    bne stepped
back:
    cmp #256-MAX_STEP
    bcs stepped
    lda #256-MAX_STEP
stepped:
    clc
    adc position,x
    sta target
    jsr flip                    ; take the old needle out
    lda target
    sta position,x
    jmp flip
still:
    rts

; Invert the pixels of the needle of dial X at its position. Positions 13-24 are
; mirror images of 11-0.
flip:
    stx which
    lda glyph_lo,x
    sta PTR
    lda glyph_hi,x
    sta PTR+1
    ldy #0
    lda position,x
    cmp #13
    bcc left_half
    sta minus
    lda #24
    sbc minus                   ; carry is set
    ldy #16
left_half:
    sty mirror
    sta width                   ; times NEEDLE
    asl a
    adc width
    asl a
    asl a
    tax
    lda #NEEDLE
    sta width
pixel:
    lda needles,x
    cmp #$ff
    beq skip
    and #$0f
    clc
    adc #5
    sta value                   ; pixel row in the face
    lda needles,x
    lsr a
    lsr a
    lsr a
    lsr a
    eor #$0f                    ; 15 - distance from the middle
    ldy mirror
    beq on_left
    eor #$1f                    ; 16 + distance
on_left:
    tay
    lsr a
    lsr a
    lsr a
    stx value+1
    tax
    lda column_offset,x
    clc
    adc value
    sta value
    tya
    and #$07
    tax
    lda bits,x
    ldy value
    eor (PTR),y
    sta (PTR),y
    ldx value+1
skip:
    inx
    dec width
    bne pixel
    ldx which
    rts

face_colours:
    .byte YELLOW, YELLOW, RED, RED,       YELLOW, GREEN, GREEN, GREEN,  YELLOW, GREEN, GREEN, YELLOW
    .byte GREEN, WHITE, WHITE, RED,       YELLOW, WHITE, WHITE, GREEN,  RED, WHITE, WHITE, RED
    .byte GREEN, WHITE, WHITE, RED,       RED, WHITE, WHITE, GREEN,     RED, WHITE, WHITE, RED

; Screen codes: "vel fuel hor"
names:
    .byte 22, 5, 12, 32, 6, 21, 5, 12, 32, 8, 15, 18

glyph_lo:
    .byte <GLYPHS, <(GLYPHS+96), <(GLYPHS+192)
glyph_hi:
    .byte >GLYPHS, >(GLYPHS+96), >(GLYPHS+192)
column_offset:
    .byte 0, 24, 48, 72
bits:
    .byte $80, $40, $20, $10, $08, $04, $02, $01

position: .byte 255, 255, 255   ; no needle drawn yet
minus:    .byte 0
value:    .word 0
width:    .byte 0
tint:     .byte 0
target:   .byte 0
which:    .byte 0
mirror:   .byte 0

; Needle positions 0-12 clockwise from the lower left stop, ten degrees apart. Each
; byte is a pixel: distance left of the middle * 16 + row - 5. $ff is unused.
needles:
    .byte $2b, $2c, $3c, $4c, $4d, $5d, $6e, $7e, $7f, $8f, $ff, $ff
    .byte $2b, $3b, $4b, $3c, $4c, $5c, $6c, $6d, $7d, $8d, $9d, $ff
    .byte $2a, $3a, $2b, $3b, $4b, $5b, $6b, $7b, $8b, $8c, $9c, $ff
    .byte $2a, $3a, $4a, $5a, $6a, $7a, $8a, $9a, $ff, $ff, $ff, $ff
    .byte $88, $98, $29, $39, $49, $59, $69, $79, $89, $2a, $3a, $ff
    .byte $67, $77, $87, $97, $38, $48, $58, $68, $29, $39, $49, $ff
    .byte $75, $85, $66, $76, $47, $57, $28, $38, $48, $29, $ff, $ff
    .byte $64, $74, $55, $65, $46, $56, $27, $37, $47, $18, $28, $38
    .byte $53, $63, $44, $54, $35, $45, $26, $36, $27, $18, $28, $ff
    .byte $42, $33, $43, $34, $25, $35, $16, $26, $17, $27, $18, $ff
    .byte $31, $22, $32, $23, $14, $24, $15, $25, $16, $07, $17, $18
    .byte $11, $12, $13, $04, $14, $05, $15, $06, $07, $ff, $ff, $ff
    .byte $00, $01, $02, $03, $04, $05, $06, $07, $ff, $ff, $ff, $ff
.assert * - needles = 13 * NEEDLE, error, "needle table"
