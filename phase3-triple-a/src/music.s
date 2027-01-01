; IRQ-driven three-voice title theme for Lunalight (canonical build).
; The player is linked at $6900 and its song at $9000 (tools/music.cfg). SYS 26880
; starts it, SYS 26883 stops it and silences the SID. The archived bank-0 build keeps
; its own earlier player, archived/music-bank0.s.
;
; The tune belongs to the title screen only. Flight has src/sound.s instead.
;
; This is the game's original music, phase1-original/lunalight-1985.sid by Steven Hardison,
; with its melody and second melody note for note. New: the bass and drums, the chords,
; the echo, and the way it builds. 20 patterns of 16 steps, 53 seconds, then it loops.
;
; Voice 1  bass, a slowly moving pulse, sharing with kick, snare and hat.
; Voice 2  the melody. Its rests carry a soft echo of an earlier note.
; Voice 3  the second melody. Its rests and long notes carry single soft chord tones.
;
; No voice uses the filter. It differs so much between SID chips that it buried the bass
; on the 6581, and without it both chips sound alike.

.setcpu "6502"

.segment "LOADADDR"
    .word entry
.segment "SONGADDR"
    .word song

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
mode_vol   = $d418
irq_vector = $0314

; The KERNAL interrupt is 60 Hz on PAL as well as NTSC, so one constant serves both.
step_ticks    = 10
pattern_steps = 16
pattern_count = 20

; Gates drop this many frames before a new note sounds. Without the gap the SID can
; start an envelope up to 33 ms late.
close_ticks   = 3
vibrato_delay = 10             ; frames a note is held before vibrato begins
pulse_rate    = $28            ; pulse-width change per frame
bass_frames   = 20             ; frames for which a bass note or drum needs attention

; Step codes below the first note.
__ = 0                         ; nothing new
ec = 1                         ; melody: rest, with the echo
ch = 1                         ; second melody: rest, with a chord tone
bs = 1                         ; bass and drums
oc = 2
kk = 3
sn = 4
ht = 5

; Notes index the frequency tables.
A1  = 7
C2  = 10
D2  = 12
E2  = 14
F2  = 15
G2  = 17
A3  = 31
B3  = 33
C4  = 34
D4  = 36
E4  = 38
F4  = 39
G4  = 41
A4  = 43
B4  = 45
C5  = 46
D5  = 48
E5  = 50
F5  = 51
G5  = 53

; Chords and beats index their tables.
am = 0
fj = 1
dm = 2
gj = 3
em = 4
cj = 5
gs = 6
toll  = 0
walk  = 1
pulse = 2
beat  = 3
full  = 4
fill  = 5
lift  = 6

; SYS entry points; their addresses are part of the BASIC contract.
entry:
    jmp install
    jmp uninstall

; One pass of the song in jiffies, at a fixed address behind the jump table. The
; title reads it to time the demo: PEEK(26886)+PEEK(26887)*256.
loop_jiffies:
    .word pattern_count * pattern_steps * step_ticks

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
    lda #close_ticks + 1       ; the first interrupt reads the first step
    sta tempo
    lda #$08
    sta pulse_width+1
    lda #bass_frames
    sta bass_age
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
    bne not_strike
    lda #step_ticks
    sta tempo
    jsr strike
not_strike:
    lda tempo
    cmp #close_ticks
    bne not_step
    jsr next_step
not_step:

    ; --- Pulse width sweeps between $0400 and $0c00; voice 3 runs in mirror image and
    ;     the bass follows at half the width.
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
    lda pulse_width+1
    lsr a
    clc
    adc #1
    sta v1+pulse_hi

    ; --- Melody, with a vibrato of about 10 cents, upwards for half of the time.
    inc melody_age
    ldx melody_note
    ldy note_hi,x
    lda melody_age
    cmp #vibrato_delay
    bcc steady
    and #4
    beq steady
    tya
    lsr a
    lsr a
    sta wobble
    tya
    clc
    adc wobble
    adc note_lo,x
    bcc wobbled
    iny
    bcs wobbled                ; always
steady:
    lda note_lo,x
wobbled:
    sta v2+freq_lo
    sty v2+freq_hi

    ; --- Second melody and chord tones.
    ldx second_note
    lda note_lo,x
    sta v3+freq_lo
    lda note_hi,x
    sta v3+freq_hi

    ; --- Bass and drums. A kick falls from a click into the bass note.
    ldx bass_age
    cpx #bass_frames
    bcs chain
    inc bass_age
    ldy bass_kind
    cpy #kk
    beq kick
    cpy #sn
    beq snare
    cpy #ht
    beq hat
bass:
    lda bass_lo
    sta v1+freq_lo
    lda bass_hi
    sta v1+freq_hi
    lda #$41
wave:
    sta bass_wave
    sta v1+control
chain:
    jmp (old_irq)
kick:
    cpx #kick_wave - kick_pitch
    bcs bass
    lda kick_pitch,x
    sta v1+freq_hi
    lda kick_wave,x
    bne wave                   ; always
snare:
    cpx #snare_wave - snare_pitch
    bcs drum_over
    lda snare_pitch,x
    sta v1+freq_hi
    lda snare_wave,x
    bne wave                   ; always
hat:
    cpx #2
    bcs drum_over
    lda #$e0
    sta v1+freq_hi
    lda #$81
    bne wave                   ; always
drum_over:
    lda #$80
    bne wave                   ; always

kick_pitch:  .byte $40,$14,$0d,$08,$05
kick_wave:   .byte $81,$41,$41,$41,$11
snare_pitch: .byte $38,$0f,$34,$30,$2c,$2c,$28,$28
snare_wave:  .byte $81,$41,$81,$81,$81,$81,$81,$81

; Read the next step and close the gates it needs. The notes begin in strike,
; close_ticks later.
next_step:
    lda step
    and #pattern_steps - 1
    bne same_pattern
    ldx pattern
    cpx #pattern_count
    bcc pattern_ready
    ldx #0
pattern_ready:
    lda melody_of,x
    jsr times_16
    sta melody_index
    lda beat_of,x
    jsr times_16
    sta beat_index
    lda second_of,x
    jsr times_16
    sta second_index
    lda #0
    rol a                      ; from row 16 on, the second melody's other page
    sta second_page
    lda volume_of,x
    sta mode_vol
    lda sing_of,x
    sta sing
    txa
    asl a
    asl a
    sta chord_index
    inx
    stx pattern
same_pattern:
    lda step                   ; a chord lasts four steps
    and #3
    bne same_chord
    ldx chord_index
    lda chords,x
    sta next_chord
    inc chord_index
same_chord:

    ldx melody_index
    lda melody,x
    sta melody_due
    beq melody_read
    lda melody_wave
    and #$fe
    sta melody_wave
    sta v2+control
melody_read:
    inc melody_index

    ldx second_index
    lda second_page
    lsr a
    lda second,x
    bcc second_read
    lda second+256,x
second_read:
    inc second_index
    sta second_due
    cmp #ch
    beq chord_tone
    bcs second_plays
    inc second_held            ; held: from the second step on, chord tones join in
    lda second_held
    cmp #2
    bcc second_done
chord_tone:
    lda #1
    sta second_held
    sta second_soft
    ldx next_chord
    inc chord_turn
    lda chord_turn
    lsr a
    lda chord_low,x
    bcc low_tone
    lda chord_high,x
low_tone:
    sta second_due
    bne second_closes          ; always
second_plays:
    lda #0
    sta second_held
    sta second_soft
second_closes:
    lda #$40
    sta v3+control
second_done:

    ldx beat_index
    inc beat_index
    lda beats,x
    sta bass_due
    beq bass_read
    lda bass_wave
    and #$fe
    sta bass_wave
    sta v1+control
    lda #bass_frames           ; and keep the code above from opening it again
    sta bass_age
    lda #0
    sta v1+attack
    sta v1+sustain
bass_read:
    inc step
    rts

; Carry keeps the last bit shifted out.
times_16:
    asl a
    asl a
    asl a
    asl a
    rts

strike:
    ldx melody_due
    beq melody_struck
    cpx #ec
    bne new_note
    ldx note_before            ; the gate stays closed, so the echo is soft
    beq melody_struck
    stx melody_note
    bne melody_struck          ; always
new_note:
    ldy newest_note
    sty note_before
    stx newest_note
    stx melody_note
    lda #0
    sta melody_age
    lda #$09
    ldx #$79
    ldy sing
    beq melody_gate
    lda #$0a
    ldx #$89
melody_gate:
    sta v2+attack
    stx v2+sustain
    lda #$41
    sta melody_wave
    sta v2+control
melody_struck:

    ldx second_due
    beq second_struck
    stx second_note
    lda #$09
    ldy #$58
    ldx second_soft
    beq second_gate
    lda #$07                   ; chord tones are softer and die away
    ldy #$28
second_gate:
    sta v3+attack
    sty v3+sustain
    lda #$41
    sta v3+control
second_struck:

    ldy bass_due
    beq bass_struck
    sty bass_kind
    lda #0
    sta bass_age
    ldx next_chord
    lda chord_root,x
    cpy #oc
    bne low_bass
    clc
    adc #12
low_bass:
    tax
    lda note_lo,x
    sta bass_lo
    lda note_hi,x
    sta bass_hi
    lda #$0a                   ; bass, or a kick that turns into bass
    ldx #$79
    cpy #sn
    bcc bass_gate
    lda #$08
    ldx #$a8
    cpy #ht
    bne bass_gate
    ldx #$44
bass_gate:
    sta v1+attack
    stx v1+sustain
bass_struck:
    rts

installed:     .byte 0
old_irq:       .word $ea31

state:                         ; cleared by install
tempo:         .byte 0
step:          .byte 0
pattern:       .byte 0
sing:          .byte 0
melody_index:  .byte 0
melody_due:    .byte 0
melody_note:   .byte 0
melody_wave:   .byte 0
melody_age:    .byte 0
newest_note:   .byte 0
note_before:   .byte 0
wobble:        .byte 0
second_index:  .byte 0
second_page:   .byte 0
second_due:    .byte 0
second_note:   .byte 0
second_soft:   .byte 0         ; 1 for a chord tone
second_held:   .byte 0         ; 0 after a melody note, 1 once it has been held or rested
chord_index:   .byte 0
chord_turn:    .byte 0
next_chord:    .byte 0
beat_index:    .byte 0
bass_due:      .byte 0
bass_kind:     .byte 0
bass_age:      .byte 0
bass_lo:       .byte 0
bass_hi:       .byte 0
bass_wave:     .byte 0
pulse_width:   .res 2, 0
pulse_falling: .byte 0
state_end:

; ------------------------------------------------------------------- song ---
; In RAM at $9000, the bottom of BASIC's string space. Strings grow down from $A000 and
; line 840 collects them every round, so they never come near it.

.segment "SONG"
song:

; Each pattern: its melody, second melody and beat below, and the volume. The volume
; builds over the first half, drops for the quiet return of the theme, and builds again.
melody_of:
    .byte 0, 1, 2, 1, 2, 1, 3, 4, 3, 5
    .byte 3, 6, 2, 1, 2, 7, 2, 6, 2, 1
second_of:
    .byte 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
    .byte 10, 11, 12, 13, 14, 15, 16, 17, 4, 18
beat_of:
    .byte toll, walk, pulse, pulse, beat, fill, full, fill, full, fill
    .byte full, fill, toll, walk, lift, fill, full, fill, beat, full
volume_of:
    .byte 8, 9, 10, 11, 12, 13, 13, 14, 15, 15
    .byte 15, 15, 9, 10, 12, 14, 14, 15, 14, 13
; 1 = the lead sings out with a fuller envelope.
sing_of:
    .byte 0, 1, 0, 1, 0, 1, 0, 1, 0, 1
    .byte 0, 1, 0, 1, 0, 1, 0, 1, 0, 1
.assert * - song = pattern_count * 5, error, "pattern list length"

; Four chords to a pattern.
chords:
    .byte am,am,am,am,  dm,am,gj,am   ; 1-2
    .byte am,am,fj,fj,  dm,am,gj,am   ; 3-4
    .byte am,am,dm,dm,  fj,cj,gj,am   ; 5-6
    .byte gj,gj,gj,gj,  gs,fj,cj,fj   ; 7-8
    .byte em,em,gj,gj,  cj,gj,dm,gj   ; 9-10
    .byte em,em,gj,gj,  gs,fj,cj,dm   ; 11-12
    .byte am,am,fj,fj,  fj,cj,gj,am   ; 13-14
    .byte am,am,fj,fj,  gs,fj,cj,fj   ; 15-16
    .byte am,am,dm,dm,  gs,fj,cj,gs   ; 17-18
    .byte fj,fj,am,am,  fj,cj,gj,am   ; 19-20
.assert * - chords = pattern_count * 4, error, "chord list length"

; Steven Hardison's melody of 1985, a sixteenth note to a step.
; __ holds the note; ec is a rest, filled with a soft echo of the note before last.
melody:
    .byte A4,__,C5,ec, A4,ec,C5,ec, A4,ec,C5,ec, A4,ec,C5,ec   ; 0
    .byte F4,A4,C5,ec, E4,ec,G4,ec, F4,F4,G4,ec, E4,ec,E5,ec   ; 1
    .byte A4,ec,C5,ec, A4,ec,C5,ec, A4,ec,C5,ec, A4,ec,C5,ec   ; 2
    .byte B4,ec,D5,ec, B4,ec,D5,ec, B4,ec,D5,ec, B4,ec,D5,ec   ; 3
    .byte G4,B4,D5,ec, F4,ec,A4,ec, G4,G4,A4,ec, F4,ec,F5,ec   ; 4
    .byte A4,C5,E5,ec, G4,ec,B4,ec, A4,A4,B4,ec, G4,ec,G5,ec   ; 5
    .byte G4,B4,D5,ec, F4,ec,A4,ec, G4,G4,F4,E4, F4,A4,F5,ec   ; 6
    .byte G4,B4,D5,ec, F4,ec,A4,ec, G4,G4,C5,E4, E5,A4,F5,ec   ; 7

; The 1985 second melody. ch is a rest, filled with a soft chord tone.
second:
    .byte D4,__,A4,G4, D4,C4,A4,ch, D4,ch,A4,G4, D4,C4,A4,__   ; 0
    .byte B3,E4,E4,G4, A3,ch,E4,ch, B3,D4,E4,ch, A3,ch,B4,ch   ; 1
    .byte D4,ch,A4,F4, D4,ch,A4,B4, D4,ch,A4,F4, D4,ch,A4,B4   ; 2
    .byte B3,E4,E4,ch, A3,ch,E4,ch, B3,D4,E4,ch, A3,ch,B4,__   ; 3
    .byte __,ch,A4,B4, __,ch,A4,G4, __,ch,A4,B4, __,ch,A4,G4   ; 4
    .byte B3,E4,E4,ch, A3,ch,E4,ch, B3,D4,E4,ch, A3,ch,B4,ch   ; 5
    .byte E4,D4,B4,A4, E4,F4,B4,A4, E4,D4,B4,A4, E4,F4,B4,A4   ; 6
    .byte C4,F4,F4,__, __,ch,F4,ch, C4,E4,F4,__, __,ch,C5,ch   ; 7
    .byte E4,ch,B4,G4, E4,ch,B4,ch, E4,D4,B4,G4, E4,D4,B4,ch   ; 8
    .byte D4,G4,G4,__, __,ch,G4,ch, D4,F4,G4,__, __,ch,D5,ch   ; 9
    .byte E4,ch,B4,ch, E4,ch,B4,ch, E4,D4,B4,ch, E4,ch,B4,ch   ; 10
    .byte C4,F4,F4,ch, A3,ch,F4,ch, C4,E4,D4,C4, D4,F4,C5,__   ; 11
    .byte __,ch,A4,__, __,ch,A4,__, __,ch,A4,__, __,ch,A4,__   ; 12
    .byte __,__,__,__, __,__,__,ch, B3,D4,__,__, __,ch,B4,__   ; 13
    .byte __,ch,A4,__, __,ch,A4,__, __,ch,A4,__, __,ch,A4,ch   ; 14
    .byte C4,F4,F4,ch, A3,ch,F4,ch, C4,E4,A4,C4, C5,F4,C5,__   ; 15
    .byte ch,B4,__,__, __,__,ch,B4, __,__,__,__, ch,B4,__,ch   ; 16
    .byte C4,F4,F4,ch, A3,ch,F4,ch, C4,E4,C4,B3, C4,E4,C5,__   ; 17
    .byte B3,__,__,ch, A3,__,__,ch, B3,D4,__,ch, A3,ch,B4,ch   ; 18

; Bass and drums: bs bass, oc bass an octave up, kk kick and bass, sn snare, ht hat.
beats:
    .byte bs,__,__,__, __,__,__,__, bs,__,__,__, __,__,__,__   ; toll
    .byte bs,__,__,__, bs,__,__,__, bs,__,__,__, bs,__,__,__   ; walk
    .byte kk,__,__,bs, __,__,oc,__, kk,__,__,bs, __,__,oc,__   ; pulse
    .byte kk,__,__,bs, sn,__,bs,__, kk,__,oc,bs, sn,__,__,oc   ; beat
    .byte kk,__,bs,bs, sn,__,bs,ht, kk,__,oc,bs, sn,__,bs,oc   ; full
    .byte kk,__,bs,bs, sn,__,bs,ht, kk,__,oc,bs, sn,bs,sn,sn   ; fill
    .byte kk,__,bs,__, kk,__,bs,__, kk,__,bs,__, sn,__,sn,sn   ; lift

; am fj dm gj em cj gs: A minor, F, D minor, G, E minor, C and G with a fourth.
chord_root:
    .byte A1, F2, D2, G2, E2, C2, G2
chord_low:
    .byte C4, A3, A3, B3, B3, C4, C4
chord_high:
    .byte E4, C4, F4, D4, G4, G4, F4

; PAL frequencies. Entries 0 and 1 are never played: those codes mean hold and rest.
note_lo:
    .byte $00, $00, $be, $e7, $14, $42, $74, $a9, $e0, $1b, $5a, $9c
    .byte $e2, $2d, $7b, $cf, $27, $85, $e8, $51, $c1, $37, $b4, $38
    .byte $c4, $59, $f7, $9d, $4e, $0a, $d0, $a2, $81, $6d, $67, $70
    .byte $89, $b2, $ed, $3b, $9c, $13, $a0, $45, $02, $da, $ce, $e0
    .byte $11, $64, $da, $76, $39, $26
note_hi:
    .byte $00, $00, $02, $02, $03, $03, $03, $03, $03, $04, $04, $04
    .byte $04, $05, $05, $05, $06, $06, $06, $07, $07, $08, $08, $09
    .byte $09, $0a, $0a, $0b, $0c, $0d, $0d, $0e, $0f, $10, $11, $12
    .byte $13, $14, $15, $17, $18, $1a, $1b, $1d, $1f, $20, $22, $24
    .byte $27, $29, $2b, $2e, $31, $34
song_end:
.assert song_end <= $9400, error, "song too long"
