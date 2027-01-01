; What the harder levels do to the fuel, for Lunalight. Linked behind src/dials.s, which
; calls burn once in every pass of the flight loop.
;
;   $6870 / 26736  stress  in: how hard the game is now, 0-250; 0 is level 1
;   $6871 / 26737  burned  out: fuel used on this pass on top of the normal amount
;   $6872          place   called by src/eva.s: where to begin looking for the ground
;
; The engine uses more fuel the harder the game is and the faster the lander moves:
; stress * (20 + speed) / 1024 units a pass. Below 256 units it keeps the alarm going.

.setcpu "6502"

.import vel, fuel, magnitude, value
.export burn

.segment "FUEL"

enable = $d015
vic    = $d000
row_zp = $fb
watch  = $7580                 ; src/cavern.s, and the next two
roof   = $7582
setrow = $7583
tick   = $940E                 ; src/mission.s: blink the marked pad

first_row = 9                  ; of the ground

stress: .byte 0
burned: .byte 0

; A = a column: point $FB at it in the first row that can hold ground, and return that
; row's first line in A. On the cavern's pad that is the row below the roof. Keeps Y.
place:
    pha
    lda #first_row
    ldx roof
    beq @open
    ldx vic+1                  ; every other pad of these levels is far higher
    cpx #200
    bcc @open
    lda roof
    adc #0                     ; carry is set
@open:
    sta row
    jsr setrow
    pla
    clc
    adc row_zp
    sta row_zp
    bcc @same
    inc row_zp+1
@same:
    lda row
    asl a
    asl a
    asl a
    adc #50                    ; carry is clear
    rts

burn:
    lda #0
    sta burned
    ldx fuel+1
    bne @enough
    cpx fuel
    beq @enough                ; empty
    lda #24
    sta watch
@enough:
    lda enable
    cmp #255                   ; the exhaust is only on with the engine
    bne @done
    lda stress
    sta factor
    lda vel
    jsr magnitude
    clc
    adc #20
    sta speed
    lda #0
    ldx #10                    ; the last two only shift: 1024, not 256
@multiply:
    lsr factor
    bcc @zero
    clc
    adc speed
@zero:
    ror a
    ror product
    dex
    bne @multiply
    sta burned
    lda product
    clc
    adc fraction
    sta fraction
    bcc @done
    inc burned
@done:
    jmp tick

fraction: .byte 0
factor:   .byte 0
speed:    .byte 0
product:  .byte 0
row:      .byte 0
