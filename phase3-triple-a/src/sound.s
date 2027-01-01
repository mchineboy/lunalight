; In-flight sound for Lunalight: two short jingles, the crash and a very quiet ambience.
;
; Fixed addresses for BASIC (canonical build only):
;
;   $6D00 / 27904  start    hook the interrupt and begin the ambience
;   $6D03 / 27907  stop     unhook it and silence the SID; safe if not started
;   $6D06 / 27910  levelup  play the level-up jingle
;   $6D09 / 27913  crash    play the crash jingle
;   $6D0C / 27916  playing  1 while a jingle sounds, otherwise 0
;   $6D0D / 27917  event    notes begun: ends at 5 for level up, 10 for crash
;   $6D0E / 27918  boom     play the explosion
;
; Everything runs from the KERNAL interrupt (60 Hz on PAL and NTSC), so BASIC
; never waits for it. Voice 1 belongs to BASIC's engine, explosion and typing
; click, and is touched here only during a jingle or the explosion; none of those
; overlaps one.
; The ambience is a filtered drone on voice 3 and sparse pings on voice 2.
;
; The title music has its own player (src/music.s). Only one of the two may be
; hooked at a time: BASIC calls stop in line 20 before the title takes over.

.setcpu "6502"

.segment "LOADADDR"
    .word entry

.segment "CODE"

v1 = $d400
v2 = $d407
v3 = $d40e
freq_lo = 0
freq_hi = 1
pulse_hi = 3
control = 4
attack = 5                     ; attack/decay
sustain = 6                    ; sustain/release
cutoff_hi  = $d416
res_route  = $d417
mode_vol   = $d418
irq_vector = $0314
alarm      = $7586             ; src/cavern.s

; Low-pass on, volume 15. BASIC writes the same value in line 240 and fades it in
; line 1400, always keeping bit 4, or the drone would drop out.
full_volume = $1f

; How loud the ambience is. A SID note always attacks to full level first, so the
; drone starts with no waveform until it has decayed to its sustain level, and a
; ping is cut off a few frames into a half-second attack.
drone_sustain = $10            ; 1 of 15
ping_attack   = $a0
ping_release  = $0a
ping_frames   = 2
echo_frames   = 1

echo_delay = 22                ; frames from a ping to its echo
ping_gap   = 100               ; least frames between pings; up to 127 more
cutoff_min = $08
cutoff_max = $20

; The explosion, in frames: a hard crack, a short gap, then the boom. Noise on voice 1
; and a falling pulse an octave or more below the engine on voice 2, both through a
; filter that closes as they fall.
boom_frame  = 6
boom_end    = 86               ; before BASIC can start the crash jingle
gap_frames = 3                 ; silence that separates jingle notes

entry:
    jmp start
    jmp stop
    jmp levelup
    jmp crash
playing:
    .byte 0
event:
    .byte 0
    jmp boom

start:
    jsr stop
    sei
    lda irq_vector
    sta old_irq
    lda irq_vector+1
    sta old_irq+1
    lda #<irq
    sta irq_vector
    lda #>irq
    sta irq_vector+1
    lda #1
    sta installed
    lda #full_volume
    sta mode_vol
    jsr begin_ambience
    cli
    rts

stop:
    sei
    lda installed
    beq unhooked
    lda old_irq
    sta irq_vector
    lda old_irq+1
    sta irq_vector+1
unhooked:
    lda #0
    sta installed
    sta playing
    sta booming
    ldx #$18
silence:
    sta v1,x
    dex
    bpl silence
    cli
    rts

levelup:
    ldx #0
    ldy #crash_first
    bne play                    ; always
crash:
    ldx #crash_first
    ldy #event_count
play:
    lda installed
    beq nothing                 ; no interrupt would ever finish the jingle
    sei
    stx event
    sty last_event
    jsr close_notes
    lda #0
    sta res_route               ; jingles bypass the filter
    lda #full_volume
    sta mode_vol
    lda #gap_frames
    sta timer
    lda #0
    sta bend
    sta booming
    lda #1
    sta playing
    cli
nothing:
    rts

boom:
    lda installed
    beq nothing
    sei
    lda #1
    sta booming
    ldx #$0d                    ; voices 1 and 2 from scratch
blank:
    lda crack,x
    sta v1,x
    dex
    bpl blank
    lda #$47                    ; everything through the filter
    sta res_route
    lda #$ff
    sta cutoff_hi
    lda #full_volume
    sta mode_vol
    cli
    rts

; Gate every voice off with the fastest envelope. Doing this a few frames before
; the next note keeps the SID from starting it late.
close_notes:
    lda #0
    sta v1+attack
    sta v1+sustain
    sta v2+attack
    sta v2+sustain
    sta v3+attack
    sta v3+sustain
    lda #$10
    sta v1+control
    lda #$40
    sta v2+control
    sta v3+control
    rts

begin_ambience:
    lda #$44                    ; light resonance, drone only
    sta res_route
    lda #0
    sta v3+attack
    sta ping_gate
    sta echoing
    lda #drone_sustain
    sta v3+sustain
    lda #1                      ; gate with no waveform: silent
    sta v3+control
    lda #ping_attack
    sta v2+attack
    lda #ping_release
    sta v2+sustain
    lda #$10
    sta v2+control
    lda #5
    sta drone_wait
    lda #ping_gap
    sta timer
    jmp set_drone

irq:
    lda playing
    bne to_jingle
    lda booming
    beq ambience
    jmp explosion
to_jingle:
    jmp jingle

; ---------------------------------------------------------------- ambience ---

ambience:
    jsr alarm
    lda drone_wait
    beq droning
    dec drone_wait
    bne droning
    lda #$21                    ; quiet by now: let the sawtooth through
    sta v3+control
droning:
    inc frame
    lda frame
    and #$07
    bne swept
    lda frame
    bne sweep
    inc slow                    ; every 256 frames; a new root every other one
    lda slow
    lsr a
    bcs sweep
    jsr set_drone
sweep:
    lda cutoff
    clc
    adc direction
    sta cutoff
    sta cutoff_hi
    cmp #cutoff_min
    beq turn_up
    cmp #cutoff_max
    bne swept
    lda #$ff
    bne turn
turn_up:
    lda #1
turn:
    sta direction
swept:

    lda ping_gate
    beq gated
    dec ping_gate
    bne gated
    lda #$10
    sta v2+control
gated:
    dec timer
    beq ping
chain:
    jmp (old_irq)

ping:
    lda echoing
    bne echo
    lda random                  ; eight-bit shift register, never 0
    asl a
    bcc no_taps
    eor #$1d
no_taps:
    sta random
    and #$07
    tax
    lda ping_lo,x
    sta v2+freq_lo
    lda ping_hi,x
    sta v2+freq_hi
    lda #1
    sta echoing
    lda #echo_delay
    ldx #ping_frames
    bne sound_ping              ; always
echo:
    lda #0
    sta echoing
    lda random
    lsr a
    clc
    adc #ping_gap
    ldx #echo_frames
sound_ping:
    sta timer
    stx ping_gate
    lda #$11
    sta v2+control
    jmp (old_irq)

set_drone:
    lda slow
    lsr a
    and #$03
    tax
    lda drone_lo,x
    sta v3+freq_lo
    lda drone_hi,x
    sta v3+freq_hi
    rts

; ----------------------------------------------------------------- jingles ---

jingle:
    dec timer
    beq next_event
    lda timer
    cmp #gap_frames
    bne sounding
    jsr close_notes
sounding:
    lda bend
    beq chain
    cmp #1
    beq vibrato
    ldx #1                      ; slide melody and harmony down
slide:
    lda note_lo,x
    sec
    sbc #20
    sta note_lo,x
    bcs slid
    dec note_hi,x
slid:
    dex
    bpl slide
    jsr write_notes
    jmp (old_irq)
vibrato:
    lda timer
    and #$07
    tax
    ldy #0
    lda wobble,x
    bpl widen
    dey
widen:
    clc
    adc note_lo
    sta note_lo
    tya
    adc note_hi
    sta note_hi
    jsr write_notes
    jmp (old_irq)

next_event:
    ldx event
    cpx last_event
    beq finished
    inc event
    lda durations,x
    sta timer
    lda bends,x
    sta bend
    lda melody_lo,x
    sta note_lo
    lda melody_hi,x
    sta note_hi
    lda harmony_lo,x
    sta note_lo+1
    lda harmony_hi,x
    sta note_hi+1
    lda bass_lo,x
    sta v1+freq_lo
    lda bass_hi,x
    sta v1+freq_hi
    jsr write_notes
    lda #$03
    sta v3+pulse_hi             ; thin harmony under a rounder melody
    lda #$08
    sta v2+pulse_hi
    sta v2+attack               ; plucked
    sta v3+attack
    lda #$09
    sta v1+attack
    lda #$80
    sta v1+sustain
    lda #$60
    sta v2+sustain
    lda #$40
    sta v3+sustain
    lda #$11
    sta v1+control
    lda #$41
    sta v2+control
    sta v3+control
    jmp (old_irq)
finished:
    lda #0
    sta playing
    jsr begin_ambience
    jmp (old_irq)

write_notes:
    lda note_lo
    sta v2+freq_lo
    lda note_hi
    sta v2+freq_hi
    lda note_lo+1
    sta v3+freq_lo
    lda note_hi+1
    sta v3+freq_hi
    rts

; --------------------------------------------------------------- explosion ---

explosion:
    inc booming
    ldx booming
    cpx #boom_frame - 2
    bcc exploded                ; the crack is still sounding
    bne body
    lda #$80                    ; cut it short: the gap makes the boom hit harder
    sta v1+control
    lda #$40
    sta v2+control
exploded:
    jmp (old_irq)
body:
    cpx #boom_frame
    bcc exploded
    bne falling
    ldx #$0d
strike:
    lda thud,x
    sta v1,x
    dex
    bpl strike
    lda thud+freq_lo+7
    sta bass
    lda thud+freq_hi+7
    sta bass+1
    lda #$60
    sta rumble
falling:
    cpx #boom_end
    bcs faded
    lda rumble                  ; close the filter
    sec
    sbc #2
    cmp #$0c
    bcc shut
    sta rumble
shut:
    lda rumble
    sta cutoff_hi
    lsr a
    lsr a
    lsr a
    adc #3
    sta v1+freq_hi              ; the noise sinks with it
    lda bass+1                  ; the pulse falls by a 64th of itself
    asl a
    asl a
    sta shifted
    lda bass
    sec
    sbc shifted
    tay
    lda bass+1
    sbc #0
    cmp #2                      ; about 30 Hz: low enough
    bcc deepest
    sta bass+1
    sty bass
    sta v2+freq_hi
    sty v2+freq_lo
deepest:
    jmp (old_irq)
faded:
    lda #0
    sta booming
    jsr begin_ambience
    jmp (old_irq)

; Registers of voices 1 and 2: freq, pulse, control, attack/decay, sustain/release.
crack:
    .word $5000, $0000
    .byte $81, $00, $f0
    .word $1000, $0800
    .byte $41, $00, $f0
thud:
    .word $0c00, $0000
    .byte $81, $0a, $0a
    .word $0680, $0800
    .byte $41, $0b, $0a

wobble: .byte 30, 30, <-30, <-30, <-30, <-30, 30, 30

crash_first = 5
event_count = 10

; Level up  : G4/E4/C2  E4/C4/G1  Ab4/C4/Ab1  Bb4/D4/Bb1  C5/E4/C2
; Crash     : Eb4/C4/C2  D4/B3/B1  Db4/Bb3/Bb1  C4/A3/Gb1  C2/Gb1/C1
; (melody/harmony/bass; bVI-bVII-I to rise, a chromatic slide to fall)
melody_lo:
    .byte $13, $ed, $a0, $02, $ce, $b2, $89, $70, $67, $5a
melody_hi:
    .byte $1a, $15, $1b, $1f, $22, $14, $13, $12, $11, $04
harmony_lo:
    .byte $ed, $67, $67, $89, $ed, $67, $6d, $81, $a2, $14
harmony_hi:
    .byte $15, $11, $11, $13, $15, $11, $10, $0f, $0e, $03
bass_lo:
    .byte $5a, $42, $74, $e0, $5a, $5a, $1b, $e0, $14, $2d
bass_hi:
    .byte $04, $03, $03, $03, $04, $04, $04, $03, $03, $02
durations:
    .byte 8, 8, 12, 12, 34, 11, 11, 11, 36, 17
bends:
    .byte 0, 0, 0, 0, 1, 0, 0, 0, 2, 2
tune_end:

; Drone roots: C2 Ab1 Eb2 Bb1
drone_lo:
    .byte $5a, $74, $2d, $e0
drone_hi:
    .byte $04, $03, $05, $03
; Pings: C5 Eb5 F5 G5 Bb5 C6 G4 Eb6
ping_lo:
    .byte $ce, $64, $76, $26, $04, $9c, $13, $c8
ping_hi:
    .byte $22, $29, $2e, $34, $3e, $45, $1a, $52

.assert (tune_end - melody_lo) = event_count * 8, error, "jingle tables"

installed:  .byte 0
old_irq:    .word $ea31
last_event: .byte 0
timer:      .byte 1
booming:    .byte 0            ; counts the frames of an explosion
rumble:     .byte 0
bass:       .word 0
shifted:    .byte 0
bend:       .byte 0            ; 0 none, 1 vibrato, 2 slide down
note_lo:    .res 2, 0          ; melody, harmony
note_hi:    .res 2, 0
drone_wait: .byte 0
frame:      .byte 0
slow:       .byte 0
cutoff:     .byte cutoff_min
direction:  .byte 1
ping_gate:  .byte 0
echoing:    .byte 0
random:     .byte $5a
