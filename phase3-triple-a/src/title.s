; Title screen for Lunalight (canonical build): a painted picture over a text panel.
; Linked at $8000 (tools/title.cfg), in the free kilobyte of VIC bank 2.
;
;   SYS 32768  unpack the picture. Run it before the music starts: it keeps
;              interrupts off for about half a second.
;   SYS 32771  fade the picture in and start the animation.
;   SYS 32774  stop, and give back the normal text screen in VIC bank 2.
;
; Rows 0-18 are a multicolour bitmap in VIC bank 3, in the RAM beneath the KERNAL.
; Rows 19-24 are the ordinary text screen at $8400, so BASIC prints there as usual.
; A raster interrupt changes over in row 19, which is black in both modes, so a
; late interrupt cannot be seen.
;
; tools/make-title-picture.py draws the picture and packs it at $C080.

.setcpu "6502"

.segment "LOADADDR"
    .word entry
.segment "HIGHADDR"
    .word high

.segment "CODE"

irq_vector = $0314
bitmap     = $e000             ; rows 0-19, then the sprite shapes at $f900
matrix     = $fc00
pointers   = $fff8
panel      = $8400             ; text screen; rows 0-18 are hidden by the picture
scroll_row = $87c0
first_shape = ($f900 - $c000) / 64
module_from = $bd00            ; command module, sprite slot 244
module_to   = $fb80
logo_copy  = $7600             ; untouched colours of logo rows 1-6
fade_lo    = $76f0             ; each colour darkened, and the same shifted left
fade_hi    = $7700

SRC  = $f7                     ; free of BASIC and the KERNAL, apart from RS-232
DST  = $f9
FROM = $fb
BITS = $fd
LEN  = $fe

; The split points, one per row of black: row 19, row 23 and the lower border.
line_text   = 204
line_scroll = 236
line_picture = 251

ship_y  = 101                  ; resting height, before the bob is added
ship_x  = 72
orbit_y = 116

entry:
    jmp prepare
    jmp show
    jmp stop
old_vector:                    ; fixed addresses for tools/verify-bank2.py
    .word 0
streams:
    .word art_bitmap, art_matrix, art_colour

; ---------------------------------------------------------------- stop
stop:
    sei
    lda old_vector
    sta irq_vector
    lda old_vector+1
    sta irq_vector+1
    lda #0
    sta $d01a
    sta $d015
    sta $d010
    sta $d01c
    lda #$0f
    sta $d019
    jsr text_mode
    jsr park
    cli
    rts

; -------------------------------------------------------------- unpack
prepare:
    lda #$0b                   ; blank until the picture is ready
    sta $d011
    lda #0
    sta $d020
    sei
    lda $01
    pha
    lda #$35                   ; RAM everywhere except the I/O registers
    sta $01
    lda #<no_nmi               ; RESTORE would jump through the picture
    sta $fffa
    lda #>no_nmi
    sta $fffb
    lda #<bitmap
    ldx #>bitmap
    ldy #0
    jsr unpack
    ldx #62
@module:
    lda module_from,x
    sta module_to,x
    dex
    bpl @module
    pla
    sta $01
    cli
    rts
no_nmi:
    rti

; A/X = destination, Y = stream number * 2
unpack:
    sta DST
    stx DST+1
    lda streams,y
    sta SRC
    lda streams+1,y
    sta SRC+1
    lda #$80
    sta BITS
    ldy #0
@next:
    jsr next_bit
    bcs @match
    jsr next_byte
    sta (DST),y
    inc DST
    bne @next
    inc DST+1
    bne @next
@match:
    lda #1
    sta LEN
@length:
    jsr next_bit
    bcc @offset
    jsr next_bit
    rol LEN
    bcc @length
    rts                        ; a length over 8 bits ends the stream
@offset:
    sty FROM+1
    jsr next_byte
    sta FROM
    asl a
    bcc @near
    lsr a                      ; far: 7 bits here and 5 more from the bit stream
    sta FROM
    ldx #5
@far:
    jsr next_bit
    rol FROM
    rol FROM+1
    dex
    bne @far
@near:
    clc                        ; source = destination - offset - 1
    lda DST
    sbc FROM
    sta FROM
    lda DST+1
    sbc FROM+1
    sta FROM+1
    inc LEN
@copy:
    lda (FROM),y
    sta (DST),y
    iny
    cpy LEN
    bne @copy
    tya
    ldy #0
    clc
    adc DST
    sta DST
    bcc @next
    inc DST+1
    bne @next

next_bit:
    asl BITS
    bne @have
    jsr next_byte
    sec
    rol a
    sta BITS
@have:
    rts

; ---------------------------------------------------------------- show
show:
    ldx #variable_count-1
    lda #0
@clear:
    sta variables,x
    dex
    bpl @clear
    sta $d015
    sta $d010
    sta $d017
    sta $d01d
    sta $d01b
    lda #<orbit_start
    sta orbit
    lda #>orbit_start
    sta orbit+1
    lda #<art_scroll
    sta next_letter+1
    lda #>art_scroll
    sta next_letter+2
    ldx #7
@sprite:
    lda shapes,x
    sta pointers,x
    lda sprite_colours,x
    sta $d027,x
    dex
    bpl @sprite
    lda #11
    sta $d025
    lda #1
    sta $d026
    lda #%00011111             ; the lander and its flame are multicolour
    sta $d01c

    ldx #39                    ; row 19 is black on black in both modes, which hides
    lda #0                     ; what the VIC fetches in the middle of the change
@blank:
    sta matrix+760,x
    sta $d800+760,x
    dex
    bpl @blank
    ldx #39                    ; the scroll text darkens towards both edges
    lda #1
@line:
    sta $dbc0,x
    dex
    bpl @line
    ldx #4
@edge:
    lda edge_colours,x
    sta $dbc0,x
    ldy mirror,x
    sta $dbc0,y
    dex
    bpl @edge

    lda #3
    sta fade
    jsr fade_step
    sei
    lda irq_vector
    sta old_vector
    lda irq_vector+1
    sta old_vector+1
    lda #<interrupt
    sta irq_vector
    lda #>interrupt
    sta irq_vector+1
    lda #2                     ; begin with the change to picture mode
    sta phase
    lda #line_picture
    sta $d012
    lda #$0b                   ; also clears the ninth bit of the raster line
    sta $d011
    lda #1
    sta $d019
    sta $d01a
    cli
@fading:
    lda $a2                    ; hold each step for 8 jiffies
    clc
    adc #8
@hold:
    cmp $a2
    bne @hold
    dec fade
    jsr fade_step
    lda fade
    bne @fading

    ldx #240                   ; the last step left the plain matrix in the panel
@keep:
    lda panel+39,x
    sta logo_copy-1,x
    dex
    bne @keep
    lda #32
@wipe:
    sta panel,x
    sta panel+$100,x
    sta panel+760-256,x
    inx
    bne @wipe
    inc ready
    rts

; Redraw every colour, darkened `fade` times. The colour stream goes first so the
; matrix is what stays behind in the panel.
fade_step:
    ldx #15
@table:
    txa
    ldy fade
    beq @set
@darker:
    sty LEN
    tay
    lda dim,y
    ldy LEN
    dey
    bne @darker
@set:
    sta fade_lo,x
    asl a
    asl a
    asl a
    asl a
    sta fade_hi,x
    dex
    bpl @table
    lda #>$d800
    ldy #4
    jsr recolour
    lda #>matrix
    ldy #2

; Unpack stream Y into the hidden part of the panel, then copy its 760 bytes to
; page A through the fade tables.
recolour:
    pha
    lda #<panel
    ldx #>panel
    jsr unpack
    pla
    sta DST+1
    lda #>panel
    sta SRC+1
    lda #0
    sta SRC
    sta DST
    tay
    lda #3                     ; 760 bytes end inside the third page
    sta LEN
@cell:
    lda (SRC),y
    and #$0f
    tax
    lda fade_lo,x
    sta BITS
    lda (SRC),y
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    lda fade_hi,x
    ora BITS
    sta (DST),y
    iny
    bne @more
    inc SRC+1
    inc DST+1
    dec LEN
@more:
    lda LEN
    cmp #1
    bne @cell
    cpy #<760                  ; row 19 belongs to the panel
    bne @cell
    rts

; ----------------------------------------------------------- interrupt
interrupt:
    lda $d019
    and #1
    bne @raster
    lda $dc0d                  ; the music: accept it, and let the next split
    cli                        ; interrupt it
    jmp (old_vector)
@raster:
    sta $d019
    ldx phase
    inx
    cpx #3
    bcc @next
    ldx #0
@next:
    lda split_lines,x
    sta $d012
    ldy phase
    stx phase
    dey
    bmi @text
    beq @scroller
    lda #$7b
    sta $d011
    lda #$f8                   ; matrix $fc00, bitmap $e000
    sta $d018
    lda $dd00
    and #$fc
    sta $dd00
    lda #$d8
    sta $d016
    lda #$3b
    sta $d011
    jsr animate
@exit:
    jmp $ea81
@text:
    jsr text_mode
    jmp @exit
@scroller:
    lda scroll_x
    ora #$c0                   ; 38 columns hide the letter that is arriving
    sta $d016
    jmp @exit

; ----------------------------------------------------------- animation
animate:
    inc ticks
    lda scroll_x               ; two pixels a frame
    sec
    sbc #2
    bpl @scrolled
    ldx #0
@shift:
    lda scroll_row+1,x
    sta scroll_row,x
    inx
    cpx #39
    bne @shift
    jsr next_letter
    sta scroll_row+39
    lda #6
@scrolled:
    and #7
    sta scroll_x

    lda ticks
    and #3
    bne @pulsed
    lda ticks
    lsr a
    lsr a
    and #15
    tax
    lda pulse,x
    ldx #39
@pulse:
    sta $db20,x
    dex
    bpl @pulse
@pulsed:
    lda ready
    bne @live
    rts
@live:

    ; stars: one at a time goes white
    lda ticks
    and #7
    bne @starred
    ldx star
    lda star_normal,x
    jsr set_star
    txa
    clc
    adc #3
    and #7
    sta star
    tax
    lda #$11
    jsr set_star
@starred:

    ; a band of light crosses the logo, leaning with the letters
    inc sweep
    lda sweep
    cmp #48
    bcs @swept
    ldy #$80
    jsr light
    lda sweep
    sec
    sbc #3
    ldy #0
    jsr light
@swept:

    ; then one corner glints
    lda #%11011111
    ldx sweep
    cpx #56
    bcc @glinted
    bne @glinting
    inc spot
@glinting:
    cpx #72
    bcs @glinted
    lda #first_shape+7
    cpx #60
    bcc @small
    cpx #68
    bcs @small
    adc #1
@small:
    sta pointers+5
    lda spot
    and #7
    tax
    lda spot_x,x
    sta $d00a
    lda spot_y,x
    sta $d00b
    lda #%11111111
@glinted:
    sta $d015

    ; the lander comes down past the logo, then hovers
    lda #ship_y
    sec
    sbc height
    beq @down
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    sec
    adc height
    sta height
@down:
    lda ticks
    lsr a
    jsr sway
    clc
    adc height
    sta $d001
    sta $d003
    adc #7                     ; the blue behind the flag
    sta $d00d
    adc #14
    sta $d005
    sta $d007
    adc #13
    sta $d009
    lda drift
    lsr a
    lsr a
    jsr sway
    clc
    adc #ship_x
    sta $d000
    sta $d004
    adc #12
    sta $d008
    sta $d00c
    adc #12
    sta $d002
    sta $d006
    lda ticks
    lsr a
    bcc @steady
    inc drift
@steady:
    and #7
    tax
    lda flames,x
    sta pointers+4

    ; the command module passes behind it
    lda ticks
    lsr a
    bcc @orbited
    lda orbit
    bne @low
    dec orbit+1
    bpl @low
    lda #<orbit_start
    sta orbit
    lda #>orbit_start
    sta orbit+1
@low:
    dec orbit
    lda orbit
    sta $d00e
    lda orbit+1
    beq @near
    lda #%10000000
@near:
    sta $d010
    lda #orbit_y
    sta $d00f
@orbited:
    rts

; The rest sits behind the picture data at $c080: $8000-$83ff is full.
.segment "ART"

high:
; The flight loop switches the lander on before it has moved it, so leave it, its
; fill and its exhaust under the top border, as line 837 does between rounds.
park:
    lda #28
    sta $d001
    sta $d003
    sta $d00d
    rts

next_byte:
    lda (SRC),y
    inc SRC
    bne @same
    inc SRC+1
@same:
    rts

; $7b is an invalid mode, which the VIC shows as black while the rest changes.
; Row 19's black colours cover the character or two fetched on the way in and out.
text_mode:
    lda #$7b
    sta $d011
    lda #$12
    sta $d018
    lda $dd00
    and #$fc
    ora #1
    sta $dd00
    lda #$c8
    sta $d016
    lda #$1b
    sta $d011
    rts

; The next character of the scroll text, in A.
next_letter:
    lda art_scroll             ; the address is the read position
    bmi @again
    inc next_letter+1
    bne @read
    inc next_letter+2
@read:
    rts
@again:
    lda #<art_scroll
    sta next_letter+1
    lda #>art_scroll
    sta next_letter+2
    lda #32
    rts

; A swing of 0-12 pixels and back over 64 steps.
sway:
    and #63
    cmp #33
    bcc @half
    eor #63
    adc #0                     ; carry is set: 64 - step
@half:
    tax
    lda sine,x
    rts

set_star:
    ldy star_lo,x
    sty @store+1
    ldy star_hi,x
    sty @store+2
@store:
    sta matrix
    rts

; Light (Y = $80) or restore (Y = 0) one slanted column of the logo, A = column.
light:
    sty mode
    ldy #0
@row:
    cmp #40                    ; also rejects columns left of the screen
    bcs @skip
    pha
    adc row_start,y
    tax
    lda logo_copy,x
    bit mode
    bpl @store
    stx keep_x
    pha
    and #$0f
    tax
    lda bright,x
    sta keep_low
    pla
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    lda bright,x
    asl a
    asl a
    asl a
    asl a
    ora keep_low
    ldx keep_x
@store:
    sta matrix+40,x
    pla
@skip:
    sec
    sbc #1
    iny
    cpy #6
    bne @row
    rts

; --------------------------------------------------------------- tables
orbit_start = 352

split_lines:
    .byte line_text, line_scroll, line_picture
row_start:
    .byte 0, 40, 80, 120, 160, 200
;     black white red cyan purple green blue yellow orange brown pink dark mid lime sky light
dim:
    .byte 0, 3, 9, 14, 6, 11, 0, 10, 9, 0, 8, 0, 11, 5, 6, 12
bright:
    .byte 0, 1, 10, 1, 14, 13, 14, 1, 7, 8, 7, 12, 15, 1, 3, 1
shapes:
    .byte first_shape, first_shape+1, first_shape+2, first_shape+3
    .byte first_shape+4, first_shape+7, first_shape+9, first_shape+10
sprite_colours:
    .byte 15, 15, 8, 8, 7, 1, 6, 15
flames:
    .byte first_shape+4, first_shape+5, first_shape+6, first_shape+5
    .byte first_shape+4, first_shape+6, first_shape+5, first_shape+6
edge_colours:
    .byte 6, 6, 6, 14, 3
mirror:
    .byte 39, 38, 37, 36, 35
pulse:
    .byte 11, 12, 15, 15, 1, 1, 1, 1, 1, 1, 1, 1, 15, 15, 12, 12
; glints sit on letter corners
spot_x:
    .byte 38, 166, 102, 246, 70, 198, 134, 246
spot_y:
    .byte 48, 48, 48, 48, 86, 48, 48, 48
sine:
    .byte 0, 0, 0, 0, 0, 1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 11, 12, 12, 12, 12, 12

.include "title-art.inc"

.segment "CODE"

variables:
phase:    .byte 0
fade:     .byte 0
ready:    .byte 0
ticks:    .byte 0
scroll_x: .byte 0
star:     .byte 0
sweep:    .byte 0
spot:     .byte 0
height:   .byte 0
drift:    .byte 0
mode:     .byte 0
keep_x:   .byte 0
keep_low: .byte 0
variable_count = * - variables
orbit:    .word 0
