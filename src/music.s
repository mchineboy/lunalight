; IRQ-driven three-voice title theme for Lunalight (canonical build).
; Linked at $6900 (tools/music.cfg): SYS 26880 starts it, SYS 26883 stops it and
; silences the SID. The archived bank-0 build keeps its own earlier player,
; archived/music-bank0.s.
;
; The tune belongs to the title screen only. Flight has src/sound.s instead.
;
; Form: 16 bars of 4/4 at 120 BPM, 32 seconds, then it loops.
;   Bars 1-6    C minor, ominous. A low brass line over a tolling bass drum-note,
;               all of it under a nearly closed filter.
;   Bars 7-8    The dominant. The bass starts to drive and the filter opens.
;   Bars 9-15   E-flat major, hopeful. The melody moves up and clears the filter.
;   Bar 16      C major, reached by Ab-Bb-C like the level-up jingle.
;
; Voice 1  sawtooth bass. Each note falls onto its pitch, which gives it the
;          thud of a timpani.
; Voice 2  melody: sawtooth in the dark bars, slow pulse-width sweep in the bright
;          ones. Slurred notes change pitch without restarting the envelope.
; Voice 3  harmony, gate never released: one held tone in the dark bars, then the
;          whole chord, one tone per frame.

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

; The KERNAL interrupt is 60 Hz on PAL as well as NTSC, so one constant serves
; both. A step is an eighth note: BPM is 1800/step_ticks.
step_ticks    = 15
steps_per_bar = 8
bar_count     = 16

; Gates drop this many frames before a new note sounds. Without the gap the SID
; can start an envelope up to 33 ms late, which makes a steady bass limp.
close_ticks   = 2
vibrato_delay = 18             ; frames a note is held before vibrato begins
pulse_rate    = $28            ; pulse-width change per frame

; Bar styles: bits 0-1 choose the bass rhythm.
toll     = 0
build    = 1
drive    = 2
fanfare  = 3
full     = $80                 ; harmony plays the whole chord
bright   = $40                 ; melody uses a pulse wave and skips the filter

; Note numbers index the frequency tables.
F1  = 0
Gb1 = 1
G1  = 2
Ab1 = 3
A1  = 4
Bb1 = 5
B1  = 6
C2  = 7
Db2 = 8
D2  = 9
Eb2 = 10
E2  = 11
F2  = 12
Gb2 = 13
G2  = 14
Ab2 = 15
A2  = 16
Bb2 = 17
B2  = 18
C3  = 19
Db3 = 20
D3  = 21
Eb3 = 22
E3  = 23
F3  = 24
Gb3 = 25
G3  = 26
Ab3 = 27
A3  = 28
Bb3 = 29
B3  = 30
C4  = 31
Db4 = 32
D4  = 33
Eb4 = 34
E4  = 35
F4  = 36
Gb4 = 37
G4  = 38
Ab4 = 39
A4  = 40
Bb4 = 41
B4  = 42
C5  = 43
Db5 = 44
D5  = 45
Eb5 = 46
E5  = 47

; SYS entry points; their addresses are part of the BASIC contract.
entry:
    jmp install
    jmp uninstall

; One pass of the song in jiffies, at a fixed address behind the jump table. The
; title reads it to time the demo: PEEK(26886)+PEEK(26887)*256.
loop_jiffies:
    .word bar_count * steps_per_bar * step_ticks

install:
    ; Stop first, so a second install cannot chain the interrupt to itself.
    jsr uninstall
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
clear_state:
    sta state,x
    dex
    bpl clear_state
    lda #1
    sta installed
    sta tempo
    lda #$08
    sta pulse_width+1
    lda bar_cutoff
    sta cutoff
    lda #$1f                   ; low-pass on, volume 15
    sta mode_vol
    lda #$a0                   ; harmony swells in over half a second and stays
    sta v3+attack
    lda #$80
    sta v3+sustain
    lda #$59
    sta v2+attack
    lda #$b9
    sta v2+sustain
    cli
    rts

uninstall:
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
    ldx #$18
silence:
    sta v1,x
    dex
    bpl silence
    cli
    rts

play_irq:
    dec tempo
    bne not_step
    lda #step_ticks
    sta tempo
    jsr next_step
not_step:
    lda tempo
    cmp #step_ticks - close_ticks
    bne not_strike
    jsr strike
not_strike:

    ; --- Filter glides one notch a frame towards the value for this bar.
    lda cutoff
    cmp cutoff_target
    beq filtered
    bcc opening
    dec cutoff
    bcs filtered               ; always
opening:
    inc cutoff
filtered:
    lda cutoff
    sta cutoff_hi

    ; --- Pulse width sweeps between $0400 and $0c00; voice 3 runs in mirror image.
    lda pulse_falling
    bne narrower
    lda pulse_width
    clc
    adc #pulse_rate
    sta pulse_width
    bcc pulsed
    inc pulse_width+1
    lda pulse_width+1
    cmp #$0c
    bne pulsed
    inc pulse_falling
    bne pulsed                 ; always
narrower:
    lda pulse_width
    sec
    sbc #pulse_rate
    sta pulse_width
    bcs pulsed
    dec pulse_width+1
    lda pulse_width+1
    cmp #$04
    bne pulsed
    dec pulse_falling
pulsed:
    lda pulse_width
    sta v2+pulse_lo
    eor #$ff
    sta v3+pulse_lo
    lda pulse_width+1
    sta v2+pulse_hi
    eor #$0f
    sta v3+pulse_hi

    ; --- Bass falls onto its pitch.
    lda bass_drop
    beq settled
    dec bass_drop
    lda bass_drop
    clc
    adc bass_hi
    sta v1+freq_hi
settled:

    ; --- Harmony: one held tone, or the whole chord a tone at a time.
    ldx #0
    bit style
    bpl one_tone
    ldx chord_tone
    inx
    cpx #3
    bcc one_tone
    ldx #0
one_tone:
    stx chord_tone
    txa
    clc
    adc chord
    tax
    ldy chord_table+1,x
    lda note_lo,y
    sta v3+freq_lo
    lda note_hi,y
    sta v3+freq_hi

    ; --- Melody vibrato, scaled to the pitch: about 13 cents each way.
    lda melody_age
    cmp #vibrato_delay
    bcs wobble
    inc melody_age
chain:
    jmp (old_irq)
wobble:
    inc wobble_phase
    lda wobble_phase
    clc
    adc #2                     ; up 2, down 4, up 2
    and #$04
    bne flatter
    lda melody_lo
    clc
    adc melody_base
    sta melody_lo
    bcc wobbled
    inc melody_hi
    bcs wobbled                ; always
flatter:
    lda melody_lo
    sec
    sbc melody_base
    sta melody_lo
    bcs wobbled
    dec melody_hi
wobbled:
    lda melody_lo
    sta v2+freq_lo
    lda melody_hi
    sta v2+freq_hi
    jmp (old_irq)

; Work out what the next step plays and close the gates it needs. The notes
; themselves begin in strike, close_ticks later.
next_step:
    lda step
    and #steps_per_bar - 1
    bne same_bar
    ldx bar
    cpx #bar_count
    bcc bar_ready
    ldx #0
    stx bar
bar_ready:
    txa
    bne melody_ready
    sta melody_index           ; song start: rewind the melody
    lda #1
    sta melody_left
melody_ready:
    lda bar_cutoff,x
    sta cutoff_target
    lda bar_style,x
    sta style
    and #$03
    tay
    lda bass_hits,y
    sta hits
    lda bass_octaves,y
    sta octaves
    inc bar
same_bar:
    lda step                   ; a chord lasts half a bar
    and #$03
    bne same_chord
    ldx chord_index
    lda song_chords,x
    sta next_chord
    inc chord_index
    lda chord_index
    cmp #bar_count * 2
    bne same_chord
    lda #0
    sta chord_index
same_chord:
    inc step

    lda #0
    sta bass_due
    asl octaves
    bcc low_octave
    lda #12
low_octave:
    ldx next_chord
    clc
    adc chord_table,x
    sta bass_note
    asl hits
    bcc no_bass
    inc bass_due
    lda #0
    sta v1+attack
    sta v1+sustain
    lda #$20
    sta v1+control
no_bass:

    lda #0
    sta melody_due
    dec melody_left
    bne no_melody
    ldx melody_index
    lda melody,x
    sta melody_note
    lda melody+1,x
    inx
    inx
    stx melody_index
    tay
    and #$7f
    sta melody_left
    lda #1
    sta melody_due
    tya
    bmi no_melody              ; slurred: leave the gate alone
    inc melody_due
    lda melody_wave
    sta v2+control
no_melody:
    rts

strike:
    lda next_chord
    sta chord
    lda #$41
    sta v3+control

    lda #$37                   ; dark: every voice through the filter
    ldx #$20
    bit style
    bvc routed
    lda #$35                   ; bright: melody bypasses it
    ldx #$40
routed:
    sta res_route

    lda melody_due
    beq melody_struck
    ldy melody_note
    lda note_lo,y
    sta melody_lo
    sta v2+freq_lo
    lda note_hi,y
    sta melody_hi
    sta melody_base
    sta v2+freq_hi
    lda #0
    sta melody_age
    sta wobble_phase
    lda melody_due
    lsr a
    beq melody_struck          ; slurred
    stx melody_wave
    inx
    stx v2+control
melody_struck:

    lda bass_due
    beq bass_struck
    ldy bass_note
    lda note_lo,y
    sta v1+freq_lo
    lda note_hi,y
    sta bass_hi
    lda #6                     ; the first frame is 5 above, and so on down
    sta bass_drop
    lda #$0b
    sta v1+attack
    lda #$3a                   ; rings down, so the tolling bass clears the melody
    sta v1+sustain
    lda #$21
    sta v1+control
bass_struck:
    rts

; ------------------------------------------------------------------- song ---

bar_style:
    .byte toll, toll, toll, toll, toll, toll
    .byte build+full, build+full
    .byte drive+full+bright, drive+full+bright, drive+full+bright, drive+full+bright
    .byte drive+full+bright, drive+full+bright, drive+full+bright, fanfare+full+bright

bar_cutoff:
    .byte $38,$50,$40,$58,$40,$60, $70,$90
    .byte $98,$a0,$98,$a0,$a0,$a8,$b0,$b8

; Which of the eight steps sound the bass, and which of those go up an octave.
;            toll       build      drive      fanfare
bass_hits:
    .byte %10000011, %11111111, %11111111, %10010010
bass_octaves:
    .byte %00000000, %00000001, %00100010, %00000000

; Bass root, then the harmony. The dark bars hold the first harmony tone.
chord_table:
cm  = * - chord_table
    .byte C2,  Eb3, G3,  C4
ab  = * - chord_table
    .byte Ab1, Eb3, Ab3, C4
fm  = * - chord_table
    .byte F1,  C3,  F3,  Ab3
db  = * - chord_table
    .byte Db2, F3,  Ab3, Db4
gs  = * - chord_table
    .byte G1,  G3,  C4,  D4
g   = * - chord_table
    .byte G1,  G3,  B3,  D4
eb  = * - chord_table
    .byte Eb2, Eb3, G3,  Bb3
bb  = * - chord_table
    .byte Bb1, F3,  Bb3, D4
c   = * - chord_table
    .byte C2,  G3,  C4,  E4

song_chords:
    .byte cm,cm, cm,cm, ab,ab, fm,fm, cm,cm, db,db, gs,g,  g,g
    .byte eb,eb, bb,bb, cm,cm, ab,ab, eb,eb, bb,bb, ab,bb, c,c
.assert * - song_chords = bar_count * 2, error, "chord list length"

; Melody: pitch and length in eighth notes. "tongue" starts a note afresh and
; "slur" moves to it without a break.
melody_steps .set 0
.macro tongue pitch, len
    .byte pitch, len
    melody_steps .set melody_steps + len
.endmacro
.macro slur pitch, len
    .byte pitch, len | $80
    melody_steps .set melody_steps + len
.endmacro

melody:
    tongue C3, 3               ; 1  Cm   an open fifth, rising
    slur   G3, 5
    tongue Ab3, 3              ; 2  Cm   and the half-step sigh
    slur   G3, 5
    tongue C4, 3               ; 3  Ab
    slur   Bb3, 1
    slur   Ab3, 4
    tongue Ab3, 3              ; 4  Fm
    slur   G3, 1
    slur   F3, 4
    tongue C3, 3               ; 5  Cm
    slur   G3, 5
    tongue Ab3, 3              ; 6  Db   the darkest chord
    slur   Db4, 5
    tongue C4, 4               ; 7  Gsus4, G
    slur   B3, 4
    tongue D4, 6               ; 8  G    pick-up into the major
    tongue D4, 2
    tongue Eb4, 1              ; 9  Eb
    slur   G4, 1
    slur   Bb4, 4
    slur   Ab4, 1
    slur   G4, 1
    tongue F4, 3               ; 10 Bb
    slur   G4, 1
    slur   F4, 2
    slur   D4, 2
    tongue Eb4, 1              ; 11 Cm
    slur   G4, 1
    slur   C5, 4
    slur   Bb4, 1
    slur   C5, 1
    tongue C5, 3               ; 12 Ab
    slur   Bb4, 1
    slur   Ab4, 4
    tongue G4, 1               ; 13 Eb
    slur   Ab4, 1
    slur   Bb4, 4
    slur   G4, 1
    slur   Bb4, 1
    tongue D5, 3               ; 14 Bb
    slur   C5, 1
    slur   Bb4, 4
    tongue Ab4, 1              ; 15 Ab, Bb
    slur   Bb4, 1
    slur   C5, 2
    tongue Bb4, 1
    slur   C5, 1
    slur   D5, 2
    tongue E5, 8               ; 16 C major
melody_end:

.assert melody_steps = bar_count * steps_per_bar, error, "melody length"
.assert melody_end - melody < 256, error, "melody too long for its index"

; PAL frequencies, F1 to E5.
note_lo:
    .byte $e7, $14, $42, $74, $a9, $e0, $1b, $5a, $9c, $e2, $2d, $7b
    .byte $cf, $27, $85, $e8, $51, $c1, $37, $b4, $38, $c4, $59, $f7
    .byte $9d, $4e, $0a, $d0, $a2, $81, $6d, $67, $70, $89, $b2, $ed
    .byte $3b, $9c, $13, $a0, $45, $02, $da, $ce, $e0, $11, $64, $da
note_hi:
    .byte $02, $03, $03, $03, $03, $03, $04, $04, $04, $04, $05, $05
    .byte $05, $06, $06, $06, $07, $07, $08, $08, $09, $09, $0a, $0a
    .byte $0b, $0c, $0d, $0d, $0e, $0f, $10, $11, $12, $13, $14, $15
    .byte $17, $18, $1a, $1b, $1d, $1f, $20, $22, $24, $27, $29, $2b

installed:     .byte 0
old_irq:       .word $ea31

state:                         ; cleared by install
tempo:         .byte 0
step:          .byte 0
bar:           .byte 0
style:         .byte 0
hits:          .byte 0
octaves:       .byte 0
chord_index:   .byte 0
chord_tone:    .byte 0
chord:         .byte 0
next_chord:    .byte 0
bass_note:     .byte 0
bass_hi:       .byte 0
bass_due:      .byte 0
bass_drop:     .byte 0
melody_index:  .byte 0
melody_left:   .byte 0
melody_note:   .byte 0
melody_due:    .byte 0         ; 1 slurred, 2 tongued
melody_wave:   .byte 0
melody_lo:     .byte 0
melody_hi:     .byte 0
melody_base:   .byte 0
melody_age:    .byte 0
wobble_phase:  .byte 0
cutoff:        .byte 0
cutoff_target: .byte 0
pulse_width:   .res 2, 0
pulse_falling: .byte 0
state_end:
