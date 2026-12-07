"""Pruebas unitarias para la línea de tiempo musical sin drift y count-in."""

from __future__ import annotations

import pytest

from src.core.models import IntervalBlock, Song
from src.core.music import (
    AccentLevel,
    CompoundBpmUnit,
    SubdivisionId,
    TimeSignature,
)
from src.core.timeline import DEFAULT_SAMPLE_RATE, build_timeline


class TestTimelinePrecision:
    def test_simple_4_4_exact_sample_positions(self) -> None:
        # 120 BPM = 0.5 s por pulso = 22,050 muestras exactas a 44,100 Hz.
        song = Song(
            name="Simple",
            blocks=[IntervalBlock(measures=2, time_signature=TimeSignature(4, 4), bpm=120.0)],
        )
        tl = build_timeline(song)

        assert tl.sample_rate == DEFAULT_SAMPLE_RATE
        assert tl.count_in_samples == 0
        assert tl.total_duration_seconds == pytest.approx(4.0)
        assert tl.total_samples == 4 * 44_100
        assert len(tl.events) == 8
        assert [e.sample_index for e in tl.events] == [i * 22_050 for i in range(8)]
        assert [e.measure_number for e in tl.events] == [1, 1, 1, 1, 2, 2, 2, 2]
        assert [e.beat_number for e in tl.events] == [1, 2, 3, 4, 1, 2, 3, 4]
        assert tl.events[0].accent == AccentLevel.DOWNBEAT
        assert tl.events[1].accent == AccentLevel.BEAT
        assert tl.events[4].accent == AccentLevel.DOWNBEAT

    def test_zero_drift_on_long_piece_with_irrational_bpm(self) -> None:
        """Verifica cero drift acumulado tras 1,000 compases con BPMs no divisibles."""
        # 113 BPM y 137 BPM generan muestras por pulso con decimales periódicos.
        # Un acumulador entero con redondeo paso a paso se desfasaría decenas de ms;
        # nuestra línea de tiempo en float64 debe mantenerse dentro de <= 0.5 muestras.
        song = Song(
            name="Obra larga",
            blocks=[
                IntervalBlock(
                    label="Sección A",
                    measures=400,
                    time_signature=TimeSignature(4, 4),
                    bpm=113.0,
                    subdivision=SubdivisionId.EIGHTH.value,
                ),
                IntervalBlock(
                    label="Sección B",
                    measures=300,
                    time_signature=TimeSignature(6, 8),
                    bpm=79.0,
                    subdivision=SubdivisionId.EIGHTH.value,
                    compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
                ),
                IntervalBlock(
                    label="Sección C",
                    measures=300,
                    time_signature=TimeSignature(3, 4),
                    bpm=137.0,
                    subdivision=SubdivisionId.BEAT.value,
                ),
            ],
        )
        tl = build_timeline(song)

        expected_duration = (
            400 * (4 * 60.0 / 113.0)
            + 300 * (2 * 60.0 / 79.0)
            + 300 * (3 * 60.0 / 137.0)
        )
        assert tl.total_duration_seconds == pytest.approx(expected_duration, rel=1e-12)
        assert abs(tl.total_samples - expected_duration * DEFAULT_SAMPLE_RATE) <= 0.5

        # Cada evento debe estar a <= 0.5 muestras de su instante teórico en float64.
        for event in tl.events:
            theoretical_sample = event.time_seconds * DEFAULT_SAMPLE_RATE
            assert abs(event.sample_index - theoretical_sample) <= 0.5

        # Monotonicidad estricta en sample_index.
        for prev, curr in zip(tl.events, tl.events[1:]):
            assert curr.sample_index > prev.sample_index

    def test_instant_bpm_and_meter_change_at_block_boundary(self) -> None:
        song = Song(
            name="Cambio inmediato",
            blocks=[
                IntervalBlock(
                    label="Intro",
                    measures=2,
                    time_signature=TimeSignature(4, 4),
                    bpm=60.0,
                ),  # 2 compases = 8.0 s exactos
                IntervalBlock(
                    label="Allegro",
                    measures=2,
                    time_signature=TimeSignature(3, 4),
                    bpm=120.0,
                ),  # 2 compases = 3.0 s exactos (0.5 s por pulso)
            ],
        )
        tl = build_timeline(song)

        # Bloque 0 tiene 8 eventos; el índice 8 es exactamente el Tiempo 1 del bloque 1.
        first_allegro = tl.events[8]
        assert first_allegro.block_index == 1
        assert first_allegro.block_label == "Allegro"
        assert first_allegro.measure_number == 3
        assert first_allegro.beat_number == 1
        assert first_allegro.accent == AccentLevel.DOWNBEAT
        assert first_allegro.bpm == 120.0
        assert first_allegro.time_signature == TimeSignature(3, 4)
        assert first_allegro.time_seconds == pytest.approx(8.0)
        assert first_allegro.sample_index == 8 * DEFAULT_SAMPLE_RATE

        # El siguiente pulso ya va al nuevo tempo (0.5 s después).
        second_allegro = tl.events[9]
        assert second_allegro.sample_index - first_allegro.sample_index == 22_050


class TestCountInAndStartBlock:
    def test_count_in_respects_start_block_and_uses_main_pulse(self) -> None:
        song = Song(
            name="Práctica desde puente",
            blocks=[
                IntervalBlock(
                    label="Intro",
                    measures=4,
                    time_signature=TimeSignature(4, 4),
                    bpm=100.0,
                ),
                IntervalBlock(
                    label="Puente",
                    measures=2,
                    time_signature=TimeSignature(3, 4),
                    bpm=90.0,
                    subdivision=SubdivisionId.EIGHTH.value,
                ),
            ],
        )
        tl = build_timeline(song, start_block_index=1, count_in_measures=2)

        # Count-in: 2 compases de 3/4 a 90 BPM en pulso base => 6 eventos (4.0 s).
        count_in_events = [e for e in tl.events if e.is_count_in]
        real_events = [e for e in tl.events if not e.is_count_in]

        assert len(count_in_events) == 6
        assert [e.measure_number for e in count_in_events] == [-2, -2, -2, -1, -1, -1]
        assert all(e.block_index == 1 and e.block_label == "Puente" for e in count_in_events)
        assert all(e.bpm == 90.0 and e.time_signature == TimeSignature(3, 4) for e in count_in_events)
        assert tl.count_in_samples == int(round(4.0 * DEFAULT_SAMPLE_RATE))

        # Bloque real: 2 compases de 3/4 en corcheas => 12 eventos, iniciando en Comp. 5.
        assert len(real_events) == 12
        assert real_events[0].measure_number == 5
        assert real_events[0].sample_index == tl.count_in_samples
        assert real_events[0].accent == AccentLevel.DOWNBEAT
        assert real_events[1].accent == AccentLevel.SUB_BEAT
        assert real_events[-1].measure_number == 6

    def test_compound_6_8_dotted_quarter_count_in_and_subdivisions(self) -> None:
        song = Song(
            name="Barcarola",
            blocks=[
                IntervalBlock(
                    label="A",
                    measures=1,
                    time_signature=TimeSignature(6, 8),
                    bpm=60.0,
                    subdivision=SubdivisionId.EIGHTH.value,
                    compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
                )
            ],
        )
        tl = build_timeline(song, count_in_measures=1)

        count_in = [e for e in tl.events if e.is_count_in]
        real = [e for e in tl.events if not e.is_count_in]

        # 1 compás de count-in en 6/8 (♩.=60) = 2 pulsos (2.0 s).
        assert len(count_in) == 2
        assert [e.accent for e in count_in] == [AccentLevel.DOWNBEAT, AccentLevel.BEAT]
        assert tl.count_in_samples == 2 * DEFAULT_SAMPLE_RATE

        # 1 compás real en corcheas = 6 eventos (2.0 s).
        assert len(real) == 6
        assert [e.accent for e in real] == [
            AccentLevel.DOWNBEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.SUB_BEAT,
        ]
        assert real[0].sample_index == 2 * DEFAULT_SAMPLE_RATE
        assert tl.total_samples == 4 * DEFAULT_SAMPLE_RATE


class TestTimelineQueriesAndValidation:
    def test_event_at_or_before_and_events_in_range(self) -> None:
        song = Song(
            name="Consulta",
            blocks=[IntervalBlock(measures=1, time_signature=TimeSignature(4, 4), bpm=120.0)],
        )
        tl = build_timeline(song)
        # Eventos en muestras: 0, 22050, 44100, 66150.

        assert tl.event_at_or_before(-1) is None
        assert tl.event_at_or_before(0).beat_number == 1
        assert tl.event_at_or_before(22_049).beat_number == 1
        assert tl.event_at_or_before(22_050).beat_number == 2
        assert tl.event_at_or_before(88_000).beat_number == 4

        in_window = tl.events_in_range(22_050, 66_150)
        assert [e.beat_number for e in in_window] == [2, 3]
        assert tl.events_in_range(100, 100) == ()

    def test_invalid_inputs_raise(self) -> None:
        empty = Song(name="Vacía")
        with pytest.raises(ValueError):
            build_timeline(empty)

        valid = Song(name="Ok", blocks=[IntervalBlock(measures=2)])
        with pytest.raises(ValueError):
            build_timeline(valid, start_block_index=1)
        with pytest.raises(ValueError):
            build_timeline(valid, start_block_index=-1)
        with pytest.raises(ValueError):
            build_timeline(valid, count_in_measures=-1)
        with pytest.raises(ValueError):
            build_timeline(valid, sample_rate=0)
