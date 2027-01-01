; The scene after a landing for Lunalight (canonical build). Linked at $5800
; (tools/eva.cfg).
;
;   $5800 / 22528  start   begin the scene under the lander, and return at once
;   $5803 / 22531  stop    clear it away; harmless if it is not running
;   $5806 / 22534  mode    in: 0 a clean landing, 1 the right leg missed the pad,
;                          2 the left leg missed it
;
; An astronaut climbs down, hops to a level spot in low gravity, plants a flag and
; salutes. If a leg missed the pad, the lander slips over its edge first, and the
; astronaut can only wave for help.
;
; It runs from the interrupt while BASIC counts up the score, so a round takes no longer
; than before. Sprite 6, the exhaust, is the astronaut's suit and the pole. The visor
; and the cloth of the flag are sprites 2 and 3, which are also the Earth: a raster
; interrupt below it gives them to the scene, another below the screen gives them back
; and moves everything. Line 630 of the game ignores the ground down to line 120, so no
; landing reaches that high.
;
; The shapes are drawn in this file and copied into three spare sprite slots in RAM
; under the BASIC ROM.

.setcpu "6502"

.segment "LOADADDR"
    .word start_entry

.segment "CODE"

vic        = $d000
msb        = $d010
raster     = $d012
enable     = $d015
multi      = $d01c
shade1     = $d025
shade3     = $d026
colour     = $d027
pointers   = $87f8
screen     = $8400
glyphs     = $8800
jiffy      = $a2
irq_vector = $0314
voice      = $d400             ; voice 1 belongs to BASIC, which clicks with it

suit_slot  = 184
visor_slot = 185
cloth_slot = 252
suit_shape  = $8000 + 64 * suit_slot
visor_shape = $8000 + 64 * visor_slot
cloth_shape = $8000 + 64 * cloth_slot

line_scene  = 84               ; the Earth ends at line 81
line_sky    = 251              ; first line of the lower border

figure_top  = 5                ; row of the sprite where the helmet begins
figure_rows = 11
foot_row    = figure_top + figure_rows - 1
pole_reach  = 7                ; pixels from the astronaut to the pole
place       = $6872            ; src/fuel.s
pad_code    = 100

settle_time = 14               ; all in jiffies
climb_time  = 18
hop_time    = 16               ; 8 pixels
rest_time   = 3
pole_time   = 8
wave_time   = 11
beep_time   = 14

start_entry:
    jmp start
    jmp stop
mode:
    .byte 0
running:
    .byte 0

; ------------------------------------------------------------------- start ---
start:
    jsr stop
    lda #0
    ldx #4
@zero:
    sta state,x                ; and step, pole, beep and phase
    dex
    bpl @zero
    lda vic
    clc
    adc #12
    sta from
    lda msb
    and #1
    adc #0
    sta from_high
    lda mode
    beq @level
    jsr find_rest
@level:
    jsr choose_spot
    jsr draw_visor
    lda ground                 ; begin behind the cabin; the tipped lander is not in
    ldx mode                   ; the way, so jump down from it
    bne @high
    clc
    adc #7
@high:
    sec
    sbc #9
    sta feet
    lda #settle_time
    sta timer
    lda jiffy
    sta moved
    sei
    lda irq_vector
    sta old_vector
    lda irq_vector+1
    sta old_vector+1
    lda #<interrupt
    sta irq_vector
    lda #>interrupt
    sta irq_vector+1
    lda #line_scene
    sta raster
    lda #$1b                   ; the title may leave the ninth bit of the line set
    sta $d011
    lda #1
    sta running
    sta $d019
    sta $d01a
    cli
    rts

; -------------------------------------------------------------------- stop ---
stop:
    sei
    lda running
    beq @idle
    lda #0
    sta running
    sta $d01a
    lda old_vector
    sta irq_vector
    lda old_vector+1
    sta irq_vector+1
    lda enable
    and #$bf
    sta enable
    jsr sky
@idle:
    cli
    rts

; --------------------------------------------------------------- interrupt ---
interrupt:
    lda $d019
    and #1
    bne @raster
    lda $dc0d                  ; the clock and the sound: accept it, and let the
    cli                        ; next split interrupt it
    jmp (old_vector)
@raster:
    sta $d019
    lda phase
    eor #1
    sta phase
    bne @scene
    lda #line_scene            ; below the screen: the Earth again, then move
    sta raster
    jsr sky
    jsr advance
    jsr show_suit
    jmp $ea81
@scene:
    lda #line_sky
    sta raster
    lda state
    cmp #2
    bcc @done                  ; nobody outside yet
    lda #visor_slot
    sta pointers+2
    lda #cloth_slot
    sta pointers+3
    lda #7
    sta colour+2
    lda #1                     ; the world flag: white, green and blue
    sta colour+3
    lda #5
    sta shade1
    lda #6
    sta shade3
    lda sprite_x
    sta vic+4
    lda cloth_x
    sta vic+6
    lda sprite_y
    sta vic+5
    ldx state
    cpx #6                     ; no cloth before the pole stands
    bcs @cloth
    lda #255                   ; out of sight
@cloth:
    sta vic+7
    lda msb
    and #$b3
    ora scene_high
    sta msb
    lda #8
    sta multi
@done:
    jmp $ea81

; Turn sprites 2 and 3 back into the Earth.
sky:
    lda #60
    sta vic+4
    sta vic+5
    sta vic+6
    sta vic+7
    lda #253
    sta pointers+2
    lda #254
    sta pointers+3
    lda #1
    sta colour+2
    lda #6
    sta colour+3
    lda #0
    sta multi
    lda msb
    and #$f3
    sta msb
    rts

; ------------------------------------------------------------------ motion ---
; One step for every jiffy since the last frame, so PAL and NTSC take equally long.
advance:
    lda moved
    cmp jiffy
    beq @drawing
    inc moved
    jsr tick
    jmp advance
@drawing:
    lda state
    cmp #2
    bcc @none
    ldx pose
    cpx drawn
    beq @none
    jsr draw_suit
@none:
    rts

tick:
    lda beep
    beq @quiet
    dec beep
    bne @quiet
    lda #$10
    sta voice+4
@quiet:
    lda mode
    beq @upright
    jsr slip
@upright:
    dec timer
    ldx state
    lda states_low,x
    sta @go+1
    lda states_high,x
    sta @go+2
@go:
    jmp $ffff

states_low:  .byte <waiting, <waiting, <climbing, <hopping, <resting, <planting, <unrolling, <saluting, <waving
states_high: .byte >waiting, >waiting, >climbing, >hopping, >resting, >planting, >unrolling, >saluting, >waving

waiting:
    lda timer
    bne still
    lda #2
    sta state
    lda #climb_time
    sta timer
    lda #0
    sta pose
still:
    rts

climbing:
    lda timer
    lsr a
    bcs @held
    lda feet
    cmp ground
    beq @held
    inc feet
@held:
    lda timer
    bne still
    beq next_hop               ; always

hopping:
    lda timer
    lsr a
    bcs @straight              ; a pixel sideways every other jiffy
    lda #1
    jsr outward
@straight:
    lda path_part              ; along the line between the two spots
    clc
    adc slope
    sta path_part
    lda path
    adc slope_high
    sta path
    ldx timer
    sec
    sbc arc,x
    sta feet
    txa
    bne still
    lda target
    sta feet
    lda #3                     ; land with bent knees
    sta pose
    lda #rest_time
    sta timer
    lda #4
    sta state
    rts

resting:
    lda timer
    bne still
    inc step
next_hop:
    ldx step
    cpx hops
    beq @arrived
    lda ground,x
    sta path
    sta feet
    lda ground+1,x
    sta target
    sec
    sbc path
    ldy #0                     ; the climb of a hop over 16 jiffies
    sty slope_high
    bcs @down
    dec slope_high
@down:
    ldy #4
@times_16:
    asl a
    rol slope_high
    dey
    bne @times_16
    sta slope
    lda #128
    sta path_part
    lda #1
    sta pose
    lda #hop_time
    sta timer
    lda #3
    sta state
    rts
@arrived:
    lda #pole_time
    sta timer
    lda mode
    bne @lost
    lda #2                     ; the pole goes down
    sta pose
    sta pole
    lda #5
    sta state
    rts
@lost:
    lda #8
    sta state
    lda #5
    sta pose
    rts

planting:
    lda timer
    bne still2
    lda #0                     ; half the cloth
    jsr draw_cloth
    lda #6
    bne then                   ; always

unrolling:
    lda timer
    bne still2
    lda #1
    jsr draw_cloth
    lda #4
    sta pose
    lda #0                     ; a radio beep, as after every call from Houston
    sta voice+5
    lda #$50
    sta voice+6
    lda #$f6
    sta voice
    lda #$a7
    sta voice+1
    lda #$11
    sta voice+4
    lda #beep_time
    sta beep
    lda #7
then:
    sta state
    lda #pole_time
    sta timer
saluting:
still2:
    rts

waving:
    lda timer
    bne still2
    lda #wave_time
    sta timer
    lda pose
    eor #3                     ; 5 and 6
    sta pose
    rts

; The lander slides over the edge of the pad: both sprites, a pixel a jiffy.
slip:
    lda state
    beq @first
    lda vic
    cmp rest_x
    beq @across
    ldx mode
    clc
    adc slide-1,x
    sta vic
    sta vic+2
    cmp wrapped-1,x
    bne @across
    lda msb                    ; across x 255: both sprites
    eor #3
    sta msb
@across:
    lda vic+1
    cmp rest_y
    beq @there
    bcs @rise
    inc vic+1
    bne @height                ; always
@rise:
    dec vic+1
@height:
    lda vic+1
    sta vic+3
@there:
    rts
@first:
    lda timer                  ; it stands for a moment, then tips
    cmp #settle_time - 6
    bcs @there
    inc state
    ldx mode
    lda tipped-1,x
    sta pointers
    lda tipped_fill-1,x
    sta pointers+1
    rts

; ----------------------------------------------------------------- drawing ---
; Work out where the sprites go. Facing right the astronaut is at column 8 and the pole
; at 15; facing left everything is mirrored.
show_suit:
    lda state
    cmp #2
    bcc @nobody
    ldx facing
    lda probe
    sec
    sbc suit_offset,x
    sta sprite_x
    lda probe_high
    sbc #0
    lsr a
    lda #0
    bcc @near
    lda #$44                   ; sprites 2 and 6
@near:
    sta scene_high
    lda probe
    clc
    adc cloth_offset,x
    sta cloth_x
    lda probe_high
    adc cloth_sign,x
    lsr a
    bcc @cloth_near
    lda scene_high
    ora #8
    sta scene_high
@cloth_near:
    lda feet
    sec
    sbc #foot_row + 1
    sta sprite_y
    sta vic+13
    lda sprite_x
    sta vic+12
    lda #1
    sta colour+6
    lda #suit_slot
    sta pointers+6
    lda enable
    ora #$40
    sta enable
@nobody:
    rts

; Copy pose X into the suit's slot, with the pole in hand or in the ground.
draw_suit:
    stx drawn
    lda pose_start,x
    tax
    ldy #0
    sty line
@row:
    lda #0
    sta bits
    sta bits+1
    lda line
    cmp #figure_top
    bcc @pole
    cmp #foot_row + 1
    bcs @pole
    lda poses,x
    sta bits
    lda poses+1,x
    sta bits+1
    inx
    inx
@pole:
    lda mode
    bne @plain
    lda pole
    bne @standing
    lda line                   ; carried: rolled up, off the ground
    cmp #3
    bcc @plain
    cmp #14
    bcs @plain
    cmp #9
    lda #1
    bcs @thin
    lda #3
@thin:
    bne @add                   ; always
@standing:
    lda line
    beq @plain
    cmp pole_end
    bcs @plain
    lda #1
@add:
    ora bits+1
    sta bits+1
@plain:
    lda facing
    bne @mirrored
    lda bits
    sta suit_shape,y
    lda bits+1
    sta suit_shape+1,y
    lda #0
    sta suit_shape+2,y
    beq @next                  ; always
@mirrored:
    stx part
    lda #0
    sta suit_shape,y
    lda bits+1
    jsr reverse
    sta suit_shape+1,y
    lda bits
    jsr reverse
    sta suit_shape+2,y
    ldx part
@next:
    iny
    iny
    iny
    inc line
    lda line
    cmp #21
    beq @drawn
    jmp @row
@drawn:
    rts

; A = its bits in the opposite order.
reverse:
    ldx #8
@bit:
    lsr a
    rol reversed
    dex
    bne @bit
    lda reversed
    rts

; The gold visor is the same in every pose.
draw_visor:
    ldx #62
    lda #0
@clear:
    sta visor_shape,x
    sta cloth_shape,x
    dex
    bpl @clear
    stx drawn                  ; 255: no pose yet
    ldx facing
    lda visor,x
    sta visor_shape + 3 * (figure_top + 1) + 1
    sta visor_shape + 3 * (figure_top + 2) + 1
    rts

; Draw half the cloth (A = 0) or all of it (A = 1). Its hoist is at the pole.
draw_cloth:
    asl a
    ora facing
    tax
    lda cloth_mask,x
    sta bits
    lda cloth_mask2,x
    sta bits+1
    lda facing
    beq @right
    lda #14
@right:
    tax
    ldy #3                     ; the top of the pole is on row 1
@row:
    lda cloth,x
    and bits
    sta cloth_shape,y
    lda cloth+1,x
    and bits+1
    sta cloth_shape+1,y
    inx
    inx
    iny
    iny
    iny
    cpy #24
    bne @row
    rts

; ------------------------------------------------------------------ places ---
; Y = the first line of the ground at pixel column probe (sprite coordinates).
surface:
    lda probe
    sec
    sbc #24
    tay
    lda probe_high
    sbc #0
    lsr a                      ; the ninth bit
    tya
    ror a
    lsr a
    lsr a
    jsr place                  ; points $fb at the row, and A = its first line
    sta line
    tya
    and #7
    tax
    lda #0
    sec
@shift:
    ror a
    dex
    bpl @shift
    sta bits                   ; the pixel within a glyph
@row:
    ldy #0
    lda ($fb),y
    cmp #32
    beq @empty
    sta code
    sta $fd                    ; glyph address: $8800 + 8 * code
    lda #>glyphs >> 3
    asl $fd
    rol a
    asl $fd
    rol a
    asl $fd
    rol a
    sta $fe
@dot:
    lda ($fd),y
    and bits
    bne @found
    iny
    cpy #8
    bne @dot
@empty:
    lda $fb
    clc
    adc #40
    sta $fb
    bcc @same
    inc $fc
@same:
    lda line
    clc
    adc #8
    sta line
    cmp #50 + 8 * 24
    bcc @row
    ldy #0
@found:
    tya
    clc
    adc line
    tay
    rts

; Move the probe by A pixels away from the lander (A = 0-127).
outward:
    ldx facing
    bne @left
    clc
    adc probe
    sta probe
    bcc @done
    inc probe_high
@done:
    rts
@left:
    sta part
    lda probe
    sec
    sbc part
    sta probe
    bcs @done
    dec probe_high
    rts

probe_lander:
    lda from
    sta probe
    lda from_high
    sta probe_high
    rts

; Find the best side and number of hops: a level spot, a short and even way.
choose_spot:
    lda #255
    sta best
    lda mode                   ; in case no spot is fit: one hop, off the edge's side
    and #1
    sta best_facing
    lda #1
    sta best_hops
    lsr a
    sta facing
@side:
    ldx mode
    dex
    cpx facing                 ; never towards the edge the lander slipped over
    beq @other
    jsr survey
@other:
    inc facing
    lda facing
    cmp #2
    bne @side
    lda best_facing
    sta facing
    lda best_hops
    sta hops
    jsr survey_ground          ; the chosen side's ground once more
    ldx hops
    lda ground,x
    sta target
    lda pole_ground,x
    sec
    sbc target
    clc
    adc #foot_row + 2          ; into the ground a little
    cmp #22
    bcc @fits
    lda #21
@fits:
    sta pole_end
    jmp probe_lander           ; from now on the probe is the astronaut

survey_ground:
    jsr probe_lander
    ldx #0
@spot:
    stx part2
    jsr surface
    ldx part2
    tya
    sta ground,x
    lda #pole_reach
    jsr outward
    jsr surface
    ldx part2
    tya
    sta pole_ground,x
    lda #1
    jsr outward
    ldx part2
    inx
    cpx #6
    bne @spot
    rts

survey:
    jsr survey_ground
    lda #0
    sta climb
    ldx #1
@hop:
    lda ground,x               ; add up the heights of the hops
    sec
    sbc ground-1,x
    jsr absolute
    clc
    adc climb
    bcc @sum
    lda #255
@sum:
    sta climb
    lda pole_ground,x          ; level between the feet and the pole?
    sec
    sbc ground,x
    jsr absolute
    cmp #16
    bcc @rough
    lda #15
@rough:
    asl a
    asl a
    asl a
    sta part
    txa                        ; nearer is better, but not in the lander's shadow
    asl a
    cpx #1
    bne @away
    lda #24
@away:
    clc
    adc part
    adc climb
    bcs @next
    sta cost
    jsr in_sight
    bcs @next
    lda cost
    cmp best
    bcs @next
    sta best
    stx best_hops
    lda facing
    sta best_facing
@next:
    inx
    cpx #6
    beq @surveyed
    jmp @hop
@surveyed:
    rts

absolute:
    bcs @positive
    eor #255
    adc #1
@positive:
    rts

; Carry set if the flag after X hops would leave the screen or meet the flag of the
; refuelling pad.
in_sight:
    jsr probe_spot
    lda probe_high             ; halves are exact enough
    lsr a
    lda probe
    ror a
    cmp #16
    bcc @no
    cmp #168
    bcs @no
    sta bits
    lda msb                    ; sprite 4, the other flag
    and #$10
    cmp #$10
    lda vic+8
    ror a
    eor #255
    sec
    adc bits                   ; how far right of its left side
    clc
    adc #4
    cmp #18
    bcs @clear
@no:
    sec
    rts
@clear:
    clc
    rts

; Probe = the middle of the flag after X hops.
probe_spot:
    stx part2
    jsr probe_lander
    lda part2
    asl a
    asl a
    asl a
    clc
    adc #pole_reach + 4
    jsr outward
    ldx part2
    rts

; A leg missed the pad: find where the lander comes to rest. Its lower foot is then
; beyond the edge, and the edge is under its belly.
find_rest:
    lda mode
    and #1
    eor #1
    sta facing                 ; the way it slips
    jsr probe_lander
    jsr surface
    sty line2
@walk:
    lda #1
    jsr outward
    jsr surface
    lda code
    cmp #pad_code
    beq @walk                  ; to the first pixel that is not pad
    ldx facing
    lda probe                  ; the sprite's column over the pixel outside
    sec
    sbc edge_column,x
    sta rest_x
    lda #5
    jsr outward
    jsr surface
    cpy line2
    bcs @falls
    lda vic                    ; the ground rises there: tip over on the spot
    sta rest_x
    ldy line2
@falls:
    tya                        ; the foot is row 19
    sec
    sbc #20
    sta rest_y
    lda line2                  ; the belly is row 13
    sec
    sbc #14
    cmp rest_y
    bcs @done
    sta rest_y
@done:
    rts

; ------------------------------------------------------------------ shapes ---
; These go into the gap behind the saved high score.
.segment "ARTADDR"
    .word arc

.segment "ART"

; How high a hop is, by the jiffies that remain.
arc: .byte 0, 2, 4, 5, 6, 7, 8, 8, 8, 8, 8, 7, 6, 5, 4, 2, 0

edge_column: .byte 8, 15

pose_start: .byte 0, 22, 44, 66, 88, 110, 132
tipped:      .byte 188, 194
tipped_fill: .byte 247, 250
slide:       .byte 1, $ff
wrapped:     .byte 0, $ff
suit_offset:  .byte 8, 15
cloth_offset: .byte 8, <-23
cloth_sign:   .byte 0, $ff
visor: .byte %11100000, %00000111

poses:
; 0: standing
    .byte %00000011, %11000000
    .byte %00000111, %11100000
    .byte %00000111, %11100000
    .byte %00000011, %11000000
    .byte %00001111, %11000000
    .byte %00001011, %11111110
    .byte %00001111, %11000000
    .byte %00000011, %11000000
    .byte %00000010, %01000000
    .byte %00000010, %01000000
    .byte %00000011, %01100000
; 1: in the air
    .byte %00000011, %11000000
    .byte %00000111, %11100000
    .byte %00000111, %11100000
    .byte %00000011, %11000000
    .byte %00001111, %11000000
    .byte %00001011, %11111110
    .byte %00001111, %11000000
    .byte %00000011, %11100000
    .byte %00000110, %00110000
    .byte %00001100, %00011000
    .byte %00001000, %00000000
; 2: planting the pole
    .byte %00000011, %11000000
    .byte %00000111, %11100000
    .byte %00000111, %11100000
    .byte %00000011, %11000000
    .byte %00001111, %11011110
    .byte %00001011, %11110000
    .byte %00001111, %11011110
    .byte %00000011, %11000000
    .byte %00000010, %01100000
    .byte %00000110, %00100000
    .byte %00000111, %00110000
; 3: knees bent
    .byte %00000000, %00000000
    .byte %00000011, %11000000
    .byte %00000111, %11100000
    .byte %00000111, %11100000
    .byte %00000011, %11000000
    .byte %00001111, %11000000
    .byte %00001011, %11111110
    .byte %00001111, %11000000
    .byte %00000011, %11100000
    .byte %00000110, %01000000
    .byte %00000011, %01100000
; 4: saluting
    .byte %00000011, %11000000
    .byte %00000111, %11110000
    .byte %00000111, %11101000
    .byte %00000011, %11001000
    .byte %00001111, %11110000
    .byte %00001011, %11000000
    .byte %00001111, %11000000
    .byte %00000011, %11000000
    .byte %00000010, %01000000
    .byte %00000010, %01000000
    .byte %00000011, %01100000
; 5: waving, arms up
    .byte %00010011, %11001000
    .byte %00010111, %11101000
    .byte %00010111, %11101000
    .byte %00001011, %11010000
    .byte %00000111, %11100000
    .byte %00000011, %11000000
    .byte %00000011, %11000000
    .byte %00000011, %11000000
    .byte %00000010, %01000000
    .byte %00000010, %01000000
    .byte %00000110, %01100000
; 6: waving, arms out
    .byte %00000011, %11000000
    .byte %00000111, %11100000
    .byte %00000111, %11100000
    .byte %01100011, %11000110
    .byte %00011111, %11111000
    .byte %00000011, %11000000
    .byte %00000011, %11000000
    .byte %00000011, %11000000
    .byte %00000010, %01000000
    .byte %00000010, %01000000
    .byte %00000110, %01100000

; The world flag in multicolour, a globe on a blue field: 01 green, 10 white, 11 blue.
; Facing right, then left.
cloth:
    .byte %11111111, %11111111
    .byte %11111110, %01111111
    .byte %11110101, %10101111
    .byte %11111001, %01101111
    .byte %11111010, %01011111
    .byte %11111110, %01111111
    .byte %11111111, %11111111
    .byte %11111111, %11111111
    .byte %11111101, %10111111
    .byte %11111010, %01011111
    .byte %11111001, %01101111
    .byte %11110101, %10101111
    .byte %11111101, %10111111
    .byte %11111111, %11111111
cloth_mask:  .byte %11111111, %00000000, %11111111, %11111111
cloth_mask2: .byte %00000000, %11111111, %11111111, %11111111

; --------------------------------------------------------------- variables ---
; The title's scratch space, which is free during a game.
.segment "SCRATCH"

; States: 0 waiting, 1 slipping, 2 climbing, 3 hopping, 4 resting, 5 planting,
; 6 unrolling, 7 saluting, 8 waving.
state:       .res 1
step:        .res 1
pole:        .res 1
beep:        .res 1
phase:       .res 1            ; these five begin at 0
timer:       .res 1
moved:       .res 1
facing:      .res 1           ; 0 right, 1 left
hops:        .res 1
pose:        .res 1
drawn:       .res 1
pole_end:    .res 1
from:        .res 1           ; where the lander's middle touched down
from_high:   .res 1
feet:        .res 1
target:      .res 1
path:        .res 1
path_part:   .res 1
slope:       .res 1
slope_high:  .res 1
sprite_x:    .res 1
sprite_y:    .res 1
cloth_x:     .res 1
scene_high:  .res 1
rest_x:      .res 1
rest_y:      .res 1
probe:       .res 1
probe_high:  .res 1
best:        .res 1
best_hops:   .res 1
best_facing: .res 1
climb:       .res 1
cost:        .res 1
code:        .res 1
line:        .res 1
line2:       .res 1
part:        .res 1
part2:       .res 1
reversed:    .res 1
bits:        .res 2
ground:      .res 6
pole_ground: .res 6
old_vector:  .res 2
