; The cavern of the later levels and the low-fuel alarm, for Lunalight (canonical build
; only). Linked with src/terrain.s, in two gaps: behind the code of src/rng.s and behind
; the terrain generator itself.
;
;   $7A20 / 31264  cavern  after the terrain: from level 6, put a rock roof over the
;                          refuelling pad, open on one side
;   $7580          watch   in: frames that the alarm goes on by itself (src/fuel.s)
;   $7581          pitch   out: the alarm's tone; bit 4 flashes the fuel reading
;   $7582 / 30082  roof    out: the lower of the roof's two rows, or 0 for no cavern
;   $7583          setrow  for src/fuel.s: point $FB and $FD at row A
;   $7586          alarm   called by src/sound.s on every interrupt
;
; tools/terrain_model.py holds the same rules; make verify-terrain compares the two.

.setcpu "6502"

.import setrow, level, padh, padc, heights

voice     = $d407              ; voice 2: the pings of the ambience
fuel      = $6508              ; src/dials.s
lookup    = $8f40              ; see tools/make-title-charset.py
scratch   = $7600              ; the landing scene is over when a level is drawn
row_zp    = $fb
colour_zp = $fd

crest     = 220
lit       = 222
shaded    = 225
underside = 252                ; then the two tips, open to the left and to the right
beep      = 6                  ; frames

.segment "ALARM"

watch:  .byte 0
pitch:  .byte $30
roof:   .byte 0                ; the lower of the roof's two rows, or 0 for no cavern
    jmp setrow

; Two tones in turn while the flight loop keeps reporting low fuel, faster as the tank
; runs dry. The sound module's pings use the same voice, so it gets its envelope back
; at the end.
alarm:
    lda watch
    beq @idle
    dec watch
    beq @hush
    dec beat
    bmi @tone
    lda beat
    cmp period
    bne @idle
    lda #$40
    sta voice+4
@idle:
    rts
@hush:
    sta beat                   ; A is 1: begin the next alarm at once
    lda #$10
    sta voice+4
    lda #$a0
    sta voice+5
    lda #$0a
    sta voice+6
    rts
@tone:
    lda fuel
    lsr a
    lsr a
    lsr a
    adc #12
    sta period
    clc
    adc #beep
    sta beat
    lda pitch
    eor #$14
    sta pitch
    sta voice+1
    lda #0
    sta voice+5
    lda #$90
    sta voice+6
    lsr a                      ; near enough to a square wave
    sta voice+3
    lda #$41
    sta voice+4
    rts

beat:   .byte 0
period: .byte 0

.segment "CAVERN"

cavern:
    lda #0
    sta roof
    lda level
    cmp #6
    bcc @none
    cmp #10                    ; every level from 10, every other one before that
    bcs @find
    lsr a
    bcs @none
@find:
    ldx #4
@pad:
    lda padh,x
    beq @next
    cmp #5
    bcc @found
@next:
    dex
    bpl @pad
@none:
    rts
@found:
    eor #$ff                   ; the pad's surface is on row 25 - height
    sec
    adc #25
    sta floor
    ldy level                  ; five rows of room, or four from level 18
    cpy #18
    sbc #5
    sta roof                   ; the lower of its two rows
    lda #2                     ; over half the pad, or three quarters from level 14
    cpy #14
    adc #0
    sta cover

; The rock between this pad and the next one on each side. The wider side is the mouth.
    lda padc,x
    sta left
    cpx #0
    beq @left_edge
    sbc padc-1,x               ; carry is set
    sbc #4
@left_edge:
    sta room                   ; columns on the left
    lda #40
    cpx #4
    beq @right_edge
    lda padc+1,x
@right_edge:
    sec
    sbc left
    sbc #4                     ; columns on the right
    cmp room
    bcc @mouth_left
    beq @mouth_left
    sta room
    lda #1
    sta side
    ldy left
    dey
    sty wall                   ; the wall is on the left
    iny
    tya
    clc
    adc #4
    tay                        ; the first column of the mouth
    lda #1
    bne @carve                 ; always
@mouth_left:
    lda #0
    sta side
    lda left
    clc
    adc #4
    sta wall
    ldy left
    dey
    lda #255
@carve:
    sta step

; Level the mouth, so that the lander can come down beside the roof.
@column:
    sty column
    lda #25
    sec
    sbc heights,y
    sta row
@clear:
    lda row
    cmp floor
    beq @clear_it
    bcs @cleared               ; already as low as the pad's rock
@clear_it:
    jsr setrow
    ldy column
    lda #32
    sta (row_zp),y
    inc row
    lda row
    cmp floor
    bcc @clear
    beq @clear
    jsr setrow
    ldy column
    lda #crest
    jsr top_cell
@cleared:
    lda column
    clc
    adc step
    tay
    dec room
    bne @column

; The wall: one or two columns up to the top of the roof.
    lda #2
    sta room
    ldy wall
@wall_column:
    cpy #40                    ; off the screen on either side
    bcs @walled
    jsr is_pad
    bcs @walled
    sty column
    lda roof
    sec
    sbc #1
    sta row
    lda #25
    sec
    sbc heights,y
    cmp row
    bcc @next_wall             ; it is higher already
    sta bottom
    lda row
    jsr setrow
    ldy column
    lda #crest
    jsr top_cell
@wall_row:
    inc row
    lda row
    jsr setrow
    ldy column
    tya
    eor row                    ; any of the four grains
    and #3
    tax
    lda lookup+4,x
    sta (row_zp),y
    lda lookup+33
    sta (colour_zp),y
    lda row
    cmp bottom
    bcc @wall_row
@next_wall:
    lda column
    sec
    sbc step
    tay
    dec room
    bne @wall_column
@walled:

; The roof, from the wall outwards; its last column is a tip.
    lda wall
    clc
    adc step
    sta column
    ldx side
@roof_column:
    dec cover
    stx side
    ldy column
    lda roof
    sec
    sbc #1
    jsr setrow
    ldy column
    ldx side
    lda #crest
    ldy cover
    bne @flat
    lda tips,x
@flat:
    ldy column
    jsr top_cell
    lda roof
    jsr setrow
    ldx side
    lda #underside
    ldy cover
    bne @plain
    lda tips+2,x
@plain:
    ldy column
    sta (row_zp),y
    lda lookup+33
    sta (colour_zp),y
    tya
    clc
    adc step
    sta column
    lda cover
    bne @roof_column
    rts

top_cell:                      ; A = a glyph of the surface
    sta (row_zp),y
    lda lookup+32
    sta (colour_zp),y
    rts

; Carry set if column Y belongs to a pad.
is_pad:
    ldx #4
@one:
    tya
    sec
    sbc padc,x
    cmp #4
    bcc @yes
    dex
    bpl @one
    clc
    rts
@yes:
    sec
    rts

tips:   .byte lit, shaded, underside + 1, underside + 2

floor     = scratch + 0
cover     = scratch + 1
left      = scratch + 2
room      = scratch + 3
side      = scratch + 4
wall      = scratch + 5
step      = scratch + 6
column    = scratch + 7
row       = scratch + 8
bottom    = scratch + 9
