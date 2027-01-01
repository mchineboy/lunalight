; Game-over music for Lunalight (canonical build): a funeral march in C minor.
; Linked at $6200 (tools/dirge.cfg).
;
;   $6200 / 25088  start    hook the interrupt and play from the top
;   $6203 / 25091  stop     unhook it and silence the SID; safe if not started
;   $6206 / 25094  playing  1 until the last note has faded, then 0
;
; One pass, 18.5 seconds at 60 beats a minute, on the KERNAL's 60 Hz interrupt. Stop
; src/sound.s first: only one player may be hooked at a time.
;
; The melody is the opening of an earlier title theme (C up to G, then the sigh A flat to G)
; set to the long, long-short rhythm of a funeral march.
;
; Voice 1  sawtooth bass that falls onto its pitch: a muffled drum on every beat.
; Voice 2  sawtooth melody, slow and dark.
; Voice 3  one held pulse tone above it, which never lets go.

.setcpu "6502"

.segment "LOADADDR"
    .word entry

.segment "CODE"

v1 = $d400
v2 = $d407
v3 = $d40e
freq_lo  = 0
freq_hi  = 1
pulse_lo = 2
pulse_hi = 3
control  = 4
attack   = 5                   ; attack/decay
sustain  = 6                   ; sustain/release
cutoff_hi  = $d416
res_route  = $d417
mode_vol   = $d418
irq_vector = $0314

unit_ticks  = 15               ; a sixteenth note
close_ticks = 2                ; gates drop this long before a fresh note
vibrato_delay = 24
fade_unit   = 66               ; the volume falls through the last 8 units
fade_ticks  = 8                ; one step each: 15 steps fill those 120 ticks
length      = 74

C1  = 0
F1  = 1
G1  = 2
Ab1 = 3
C2  = 4
B2  = 5
C3  = 6
D3  = 7
Eb3 = 8
F3  = 9
G3  = 10
Ab3 = 11
B3  = 12
C4  = 13
Eb4 = 14

entry:
    jmp start
    jmp stop
playing:
    .byte 0

start:
    jsr stop
    sei
    lda irq_vector
    sta old_irq
    lda irq_vector+1
    sta old_irq+1
    lda #<play_irq
    sta irq_vector
    lda #>play_irq
    sta irq_vector+1
    ldx #state_end - state - 1
    lda #0
@clear:
    sta state,x
    dex
    bpl @clear
    ldx #2
    lda #1
@due:
    sta left,x                 ; every voice has a note due at once
    dex
    bpl @due
    sta tempo
    sta installed
    sta playing
    lda #fade_ticks
    sta fade_left
    lda #$1f                   ; low-pass on, volume 15
    sta volume
    sta mode_vol
    lda #$37                   ; every voice through the filter
    sta res_route
    lda #$30
    sta cutoff
    lda #$a0                   ; the held tone swells in
    sta v3+attack
    lda #$70
    sta v3+sustain
    lda #$06
    sta v3+pulse_hi
    cli
    rts

stop:
    sei
    lda installed
    beq @unhooked
    lda old_irq
    sta irq_vector
    lda old_irq+1
    sta irq_vector+1
@unhooked:
    lda #0
    sta installed
    sta playing
    cli                        ; unhooked, so nothing else writes to the SID now
; The interrupt calls this too, before the KERNAL has acknowledged the timer, so it
; must leave interrupts masked.
silence:
    ldx #$18
    lda #0
@voice:
    sta v1,x
    dex
    bpl @voice
    rts

quiet:
    jmp (old_irq)
finished:
    lda #0
    sta playing
    jsr silence
    jmp (old_irq)

play_irq:
    lda playing
    beq quiet
    dec tempo
    bne @within
    lda #unit_ticks
    sta tempo
    lda unit
    cmp #length
    beq finished
    jsr next_unit
    inc unit
@within:
    lda tempo
    cmp #close_ticks
    bne @held
    jsr close_gates
@held:

    ; the filter opens and closes like breath, one notch a frame
    lda cutoff
    cmp cutoff_target
    beq @filtered
    bcc @opening
    dec cutoff
    bcs @filtered              ; always
@opening:
    inc cutoff
@filtered:
    lda cutoff
    sta cutoff_hi

    ; held tone: the pulse width drifts to and fro
    inc frame
    lda frame
    bpl @widening
    eor #$ff
@widening:
    asl a
    sta v3+pulse_lo

    ; drum: fall onto the pitch
    lda bass_drop
    beq @settled
    dec bass_drop
    lda bass_drop
    clc
    adc bass_hi
    sta v1+freq_hi
@settled:

    lda unit                   ; counts the unit in progress from 1
    cmp #fade_unit + 1
    bcc @loud
    dec fade_left
    bne @loud
    lda #fade_ticks
    sta fade_left
    lda volume
    and #$0f
    beq @loud
    dec volume
    lda volume
    sta mode_vol
@loud:

    lda melody_age
    cmp #vibrato_delay
    bcs wobble
    inc melody_age
    jmp (old_irq)
wobble:
    lda frame                  ; up 4 frames, down 4
    and #$07
    cmp #$04
    lda melody_lo
    ldy melody_hi
    bcs @flat
    adc wobble_size
    bcc @set
    iny
    bcs @set                   ; always
@flat:
    sbc wobble_size
    bcs @set
    dey
@set:
    sta v2+freq_lo
    sty v2+freq_hi
    jmp (old_irq)

; Gates that must close before the coming unit, with the fastest envelope, so that
; the SID starts the next note on time.
close_gates:
    lda left                   ; drum
    cmp #1
    bne @melody
    lda #0
    sta v1+attack
    sta v1+sustain
    lda #$20
    sta v1+control
@melody:
    lda left+1
    cmp #1
    bne @done
    ldx place+1
    lda melody+1,x
    bmi @done                  ; slurred: no gap
    lda #0
    sta v2+attack
    sta v2+sustain
    lda #$20
    sta v2+control
@done:
    rts

next_unit:
    lda unit                   ; a breath lasts half a bar
    and #$07
    bne @same_breath
    lda unit
    lsr a
    lsr a
    lsr a
    tax
    lda breath,x
    sta cutoff_target
@same_breath:

    dec left
    bne @no_drum
    ldx place
    lda drum+1,x
    sta left
    ldy drum,x
    inx
    inx
    stx place
    lda note_lo,y
    sta v1+freq_lo
    lda note_hi,y
    sta bass_hi
    lda #6
    sta bass_drop
    lda #$0b
    sta v1+attack
    lda #$3b
    sta v1+sustain
    lda #$21
    sta v1+control
@no_drum:

    dec left+1
    bne @no_melody
    ldx place+1
    lda melody+1,x
    php                        ; negative: slurred
    and #$7f
    sta left+1
    ldy melody,x
    inx
    inx
    stx place+1
    lda note_lo,y
    sta melody_lo
    sta v2+freq_lo
    lda note_hi,y
    sta melody_hi
    sta v2+freq_hi
    asl a                      ; about 12 cents each way
    sta wobble_size
    lda #0
    sta melody_age
    plp
    bmi @no_melody
    lda #$59
    sta v2+attack
    lda #$ba
    sta v2+sustain
    lda #$21
    sta v2+control
@no_melody:

    dec left+2
    bne @no_held
    ldx place+2
    lda held+1,x
    sta left+2
    ldy held,x
    inx
    inx
    stx place+2
    lda note_lo,y
    sta v3+freq_lo
    lda note_hi,y
    sta v3+freq_hi
    lda #$41
    sta v3+control
@no_held:
    rts

; ------------------------------------------------------------------- score ---
; Pitch, then length in sixteenths. Bit 7 of a melody length is a slur into the note.
slur = $80

melody:
    .byte C3, 4,  C3, 3,  C3, 1,  G3, 6,  Ab3, 2+slur
    .byte G3, 4,  F3, 3,  Eb3, 1,  D3, 8
    .byte C4, 4,  C4, 3,  C4, 1,  Ab3, 4,  F3, 4+slur
    .byte Eb3, 4,  D3, 3,  Eb3, 1,  D3, 6,  B2, 2+slur
    .byte C3, 10
held:
    .byte Eb3, 8,  C4, 8
    .byte C4, 8,  B3, 8
    .byte Eb4, 8,  C4, 8
    .byte C4, 8,  B3, 8
    .byte Eb3, 10
drum:
    .byte C2, 4,  G1, 4,  C2, 4,  F1, 4
    .byte C2, 4,  Ab1, 4,  G1, 4,  G1, 4
    .byte Ab1, 4,  Ab1, 4,  F1, 4,  F1, 4
    .byte G1, 4,  G1, 4,  G1, 4,  G1, 4
    .byte C2, 4,  C1, 6
breath:
    .byte $38, $58, $50, $40, $60, $50, $48, $40, $38, $30

; PAL frequencies.
note_lo:
    .byte $2d, $e7, $42, $74, $5a, $37, $b4, $c4, $59, $9d, $0a, $d0, $6d, $67, $b2
note_hi:
    .byte $02, $02, $03, $03, $04, $08, $08, $09, $0a, $0b, $0d, $0d, $10, $11, $14

installed: .byte 0
old_irq:   .word $ea31
state:
tempo:         .byte 0
unit:          .byte 0
left:          .res 3, 0       ; units to the next note: drum, melody, held
place:         .res 3, 0
cutoff:        .byte 0
cutoff_target: .byte 0
frame:         .byte 0
bass_drop:     .byte 0
bass_hi:       .byte 0
melody_age:    .byte 0
melody_lo:     .byte 0
melody_hi:     .byte 0
wobble_size:   .byte 0
volume:        .byte 0
fade_left:     .byte 0
state_end:
