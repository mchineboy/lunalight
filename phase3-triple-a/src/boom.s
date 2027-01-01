; The crash explosion for Lunalight (canonical build). Linked at $5F00 (tools/boom.cfg).
;
;   $5F00 / 24320  explode  blow up the lander where sprite 0 stands; returns when the
;                           smoke has cleared, about a second later
;
; The picture is 48x42 pixels: four multicolour sprites per frame, drawn by
; tools/make-explosion.py into RAM under the BASIC ROM. Top left and right are sprites
; 0 and 1, bottom left and right sprites 6 and 7. A leg and a chunk of cabin fly out of
; it on sprites 2 and 3.
;
; Nothing else leaves the screen meanwhile. Sprite 7 is also the command module, and 2
; and 3 are the Earth; both are high above any crash, so those three sprites change
; places twice a frame. Below the module they belong to the explosion, and below the
; screen they turn back. All other changes are made below the screen too, where they
; cannot show.
;
; Everything is timed in jiffies, so it lasts as long on PAL as on NTSC. The sound is
; separate (src/sound.s).

.setcpu "6502"

.segment "LOADADDR"
    .word explode

.segment "CODE"

vic      = $d000
msb      = $d010
raster   = $d012
enable   = $d015
multi    = $d01c
shade1   = $d025
shade3   = $d026
colour   = $d027
pointers = $87f8
jiffy    = $a2

frames       = 12
first_shape  = 128
first_piece  = first_shape + 4 * frames
below_screen = 251             ; first line of the lower border
below_module = 82              ; the Earth ends at line 81, a crash starts at 109
piece_top    = 109             ; a piece may not rise into the lines above
gravity      = 28              ; 1/256 pixels per jiffy, every jiffy

explode:
    lda msb
    tay
    and #$30                   ; the flag's high bits
    sta high
    tya
    and #1
    sta place_high
    sta place_high+1           ; the pieces start where the lander is
    tay
    lda vic
    sta place
    sta place+1
    sec
    sbc #12
    sta left
    tya
    sbc #0
    bcs @on_screen
    lda #0                     ; off the left edge: anywhere below 24 is hidden
    sta left
@on_screen:
    beq @left_done
    lda #$41                   ; sprites 0 and 6
    ora high
    sta high
@left_done:
    lda vic
    clc
    adc #12
    sta right
    tya
    adc #0
    lsr a                      ; carry: the right half is past x 255
    lda #0
    ror a
    sta right_high             ; $80, sprite 7's bit, or 0
    beq @right_done
    lda #$02                   ; sprite 1
    ora high
    sta high
@right_done:
    lda vic+1
    sta height
    sta height+1
    sec
    sbc #11
    sta top
    lda vic+14
    sta module_x
    ldx #3
@launch:
    lda launch,x
    sta rise,x                 ; rise and rise_part
    dex
    bpl @launch
    inx
    stx frame
    lda jiffy
    sta due
    sta moved

next_frame:
    lda due
    clc
    adc durations,x
    sta due

show:
    lda #below_screen
    jsr wait_line
    ldx frame
    cpx #frames
    bne @picture
    jmp finish
@picture:
    lda dark,x
    sta shade1
    lda bright,x
    sta shade3
    lda middle,x
    sta colour
    sta colour+1
    sta colour+6
    txa
    clc
    adc #first_shape
    sta pointers
    adc #frames
    sta pointers+1
    adc #frames
    sta pointers+6
    lda left
    sta vic
    sta vic+12
    lda right
    sta vic+2
    lda top
    sta vic+1
    sta vic+3
    clc
    adc #21
    sta vic+13
    lda high
    sta msb
    lda #$43
    sta multi
    jsr scenery
    lda #$ff
    sta enable
    jsr fly

    lda #below_module
    jsr wait_line
    ldx frame
    lda middle,x
    sta colour+7
    txa
    clc
    adc #first_shape + 3 * frames
    sta pointers+7
    lda right
    sta vic+14
    lda vic+13
    sta vic+15
    lda #15
    sta colour+2
    sta colour+3
    lda jiffy                  ; the pieces tumble opposite ways
    lsr a
    lsr a
    and #3
    tax
    ora #first_piece
    sta pointers+2
    txa
    eor #3
    ora #first_piece + 4
    sta pointers+3
    lda shown
    sta vic+4
    lda shown+1
    sta vic+6
    lda shown_y
    sta vic+5
    lda shown_y+1
    sta vic+7
    lda high
    ora right_high
    ora shown_high
    sta msb
    lda #$c3
    sta multi

    lda jiffy
    sec
    sbc due
    bmi again
    inc frame
    ldx frame
    jmp next_frame
again:
    jmp show

finish:
    lda #$bc                   ; everything but the lander, its fill and exhaust
    sta enable
    lda #12
    sta vic+1
    sta vic+3
    lda high
    and #$30
    sta msb
    lda #0
    sta multi
; Turn sprites 2, 3 and 7 back into the Earth and the command module.
scenery:
    lda module_x
    sta vic+14
    lda #55
    sta vic+15
    lda #15
    sta colour+7
    lda #244
    sta pointers+7
    lda #60
    sta vic+4
    sta vic+5
    sta vic+6
    sta vic+7
    lda #1
    sta colour+2
    lda #6
    sta colour+3
    lda #253
    sta pointers+2
    lda #254
    sta pointers+3
    rts

; Move both pieces by as many steps as there were jiffies since the last time, then
; work out where to show them.
fly:
    lda moved
    cmp jiffy
    beq @moved
    inc moved
    ldx #1
@piece:
    lda place_part,x
    clc
    adc drift_part,x
    sta place_part,x
    lda place,x
    adc drift,x
    sta place,x
    lda place_high,x
    adc drift_high,x
    sta place_high,x
    lda rise_part,x
    clc
    adc #gravity
    sta rise_part,x
    bcc @falling
    inc rise,x
@falling:
    lda height_part,x
    clc
    adc rise_part,x
    sta height_part,x
    lda height,x
    adc rise,x
    sta height,x
    dex
    bpl @piece
    bmi fly                    ; always
@moved:
    lda #0
    sta shown_high
    ldx #1
@show:
    lda height,x
    cmp #piece_top
    bcs @low_enough
    lda #piece_top
@low_enough:
    sta shown_y,x
    lda place,x
    sta shown,x
    lda place_high,x
    beq @next
    bmi @hidden
    lda shown_high
    ora high_bit,x
    sta shown_high
    lda shown,x
    cmp #90                    ; past the right edge
    bcc @next
@hidden:
    lda #0
    sta shown,x
    lda shown_high
    and keep_bit,x
    sta shown_high
@next:
    dex
    bpl @show
    rts

; Wait until the beam is at line A or a little below it: 26 lines are allowed, as the
; interrupt may hold the program up for some of them.
wait_line:
    sta line
@wait:
    lda raster
    sec
    sbc line
    cmp #26
    bcs @wait
    rts

; Shades of each frame, as in tools/make-explosion.py, and how long it stays.
dark:      .byte  7,  8,  8,  2,  2,  9,  9,  9, 11, 11, 11, 11
middle:    .byte  1,  7,  7,  8,  8,  8,  2,  2,  9,  9, 12, 12
bright:    .byte  1,  1,  1,  7,  7,  7,  8,  8,  8, 12, 15, 15
durations: .byte  2,  3,  4,  5,  5,  6,  6,  6,  6,  6,  6,  7

; The leg flies left at 1.4 pixels a jiffy, the cabin right at 1.1.
drift_part: .byte <-358, <282
drift:      .byte >-358, >282
drift_high: .byte $ff, 0
launch:     .byte >-820, >-900, <-820, <-900
high_bit:   .byte $04, $08
keep_bit:   .byte $fb, $f7

rise:       .res 2, 0          ; pixels per jiffy, downwards
rise_part:  .res 2, 0
place_part: .res 2, 0
place:      .res 2, 0
place_high: .res 2, 0
height_part: .res 2, 0
height:     .res 2, 0
shown:      .res 2, 0
shown_y:    .res 2, 0
shown_high: .byte 0
high:       .byte 0
right_high: .byte 0
left:       .byte 0
right:      .byte 0
top:        .byte 0
module_x:   .byte 0
frame:      .byte 0
due:        .byte 0
moved:      .byte 0
line:       .byte 0
