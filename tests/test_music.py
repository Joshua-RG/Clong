"""Pruebas unitarias para firmas de compás, subdivisiones y modelos musicales."""

from __future__ import annotations

import pytest

from src.core.models import AppSettings, IntervalBlock, Song, Timbre, format_duration
from src.core.music import (
    SUBDIVISIONS,
    AccentLevel,
    CompoundBpmUnit,
    MeasurePattern,
    MeasureStep,
    SubdivisionId,
    SubdivisionRegistry,
    SubdivisionSpec,
    TimeSignature,
)


class TestTimeSignature:
    def test_parse_and_str(self) -> None:
        ts = TimeSignature.parse("6/8")
        assert ts == TimeSignature(6, 8)
        assert str(ts) == "6/8"

    @pytest.mark.parametrize("raw", ["4/4", "3/4", "2/4", "5/4", "3/8"])
    def test_simple_meters(self, raw: str) -> None:
        ts = TimeSignature.parse(raw)
        assert ts.is_compound is False

    @pytest.mark.parametrize("raw,groups", [("6/8", 2), ("9/8", 3), ("12/8", 4)])
    def test_compound_meters(self, raw: str, groups: int) -> None:
        ts = TimeSignature.parse(raw)
        assert ts.is_compound is True
        assert ts.compound_groups == groups

    @pytest.mark.parametrize("bad", ["", "4", "4/3", "0/4", "-2/4", "a/b", "4/4/4"])
    def test_invalid_time_signatures_raise(self, bad: str) -> None:
        with pytest.raises(ValueError):
            TimeSignature.parse(bad)

    def test_compound_bpm_unit_duration_equivalence(self) -> None:
        ts = TimeSignature(6, 8)
        # ♩. = 60 BPM equivale exactamente a ♪ = 180 BPM en duración de compás (2.0 s).
        dur_dotted = ts.seconds_per_measure(60.0, CompoundBpmUnit.DOTTED_QUARTER)
        dur_eighth = ts.seconds_per_measure(180.0, CompoundBpmUnit.EIGHTH)
        assert dur_dotted == pytest.approx(2.0)
        assert dur_eighth == pytest.approx(2.0)


class TestSubdivisions:
    def test_simple_4_4_beat_pattern(self) -> None:
        pattern = SUBDIVISIONS.build_pattern(SubdivisionId.BEAT.value, TimeSignature(4, 4))
        assert pattern.beats_per_measure == 4
        assert pattern.steps_per_beat == 1
        assert [s.accent for s in pattern.steps] == [
            AccentLevel.DOWNBEAT,
            AccentLevel.BEAT,
            AccentLevel.BEAT,
            AccentLevel.BEAT,
        ]

    def test_simple_3_4_eighth_pattern(self) -> None:
        pattern = SUBDIVISIONS.build_pattern(SubdivisionId.EIGHTH.value, TimeSignature(3, 4))
        assert pattern.beats_per_measure == 3
        assert pattern.steps_per_beat == 2
        assert pattern.total_steps == 6
        assert [s.accent for s in pattern.steps] == [
            AccentLevel.DOWNBEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.BEAT,
            AccentLevel.SUB_BEAT,
        ]
        assert [s.beat_number for s in pattern.steps] == [1, 1, 2, 2, 3, 3]

    def test_compound_6_8_dotted_quarter_beat_and_eighth(self) -> None:
        ts = TimeSignature(6, 8)

        beat_pat = SUBDIVISIONS.build_pattern(
            SubdivisionId.BEAT.value, ts, CompoundBpmUnit.DOTTED_QUARTER
        )
        assert beat_pat.beats_per_measure == 2
        assert [s.accent for s in beat_pat.steps] == [
            AccentLevel.DOWNBEAT,
            AccentLevel.BEAT,
        ]

        eighth_pat = SUBDIVISIONS.build_pattern(
            SubdivisionId.EIGHTH.value, ts, CompoundBpmUnit.DOTTED_QUARTER
        )
        assert eighth_pat.beats_per_measure == 2
        assert eighth_pat.steps_per_beat == 3
        assert eighth_pat.total_steps == 6
        assert [s.accent for s in eighth_pat.steps] == [
            AccentLevel.DOWNBEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.SUB_BEAT,
        ]
        assert [s.beat_number for s in eighth_pat.steps] == [1, 1, 1, 2, 2, 2]

    def test_compound_9_8_eighth_bpm_unit_preserves_ternary_accents(self) -> None:
        ts = TimeSignature(9, 8)
        pattern = SUBDIVISIONS.build_pattern(
            SubdivisionId.BEAT.value, ts, CompoundBpmUnit.EIGHTH
        )
        assert pattern.beats_per_measure == 9
        assert pattern.total_steps == 9
        assert [s.accent for s in pattern.steps] == [
            AccentLevel.DOWNBEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.BEAT,
            AccentLevel.SUB_BEAT,
            AccentLevel.SUB_BEAT,
        ]

    def test_registry_is_extensible_for_future_subdivisions(self) -> None:
        registry = SubdivisionRegistry()

        def build_triplets(ts: TimeSignature, unit: CompoundBpmUnit) -> MeasurePattern:
            steps = tuple(
                MeasureStep(
                    step_index=i,
                    beat_number=(i // 3) + 1,
                    sub_index=i % 3,
                    accent=(
                        AccentLevel.DOWNBEAT
                        if i == 0
                        else (AccentLevel.BEAT if i % 3 == 0 else AccentLevel.SUB_BEAT)
                    ),
                )
                for i in range(ts.numerator * 3)
            )
            return MeasurePattern(
                time_signature=ts,
                compound_bpm_unit=unit,
                subdivision_key="triplet",
                beats_per_measure=ts.numerator,
                steps_per_beat=3,
                steps=steps,
            )

        registry.register(
            SubdivisionSpec(
                key="triplet",
                label="Tresillos",
                description="Tres notas por pulso.",
                build_pattern=build_triplets,
            )
        )

        pattern = registry.build_pattern("triplet", TimeSignature(4, 4))
        assert pattern.total_steps == 12
        assert pattern.steps_per_beat == 3


class TestModels:
    def test_song_ranges_and_total_duration(self) -> None:
        song = Song(
            name="Nocturno de prueba",
            blocks=[
                IntervalBlock(
                    label="Intro",
                    measures=5,
                    time_signature=TimeSignature(4, 4),
                    bpm=120.0,
                ),  # 5 * 2.0s = 10.0s -> Comp. 1–5
                IntervalBlock(
                    label="Tema A",
                    measures=5,
                    time_signature=TimeSignature(3, 4),
                    bpm=90.0,
                ),  # 5 * 2.0s = 10.0s -> Comp. 6–10
                IntervalBlock(
                    label="Coda",
                    measures=1,
                    time_signature=TimeSignature(6, 8),
                    bpm=60.0,
                    compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
                ),  # 1 * 2.0s = 2.0s -> Comp. 11
            ],
        )

        assert song.total_measures == 11
        assert song.total_duration_seconds == pytest.approx(22.0)
        assert song.format_duration() == "00:22"

        ranges = song.block_ranges()
        assert len(ranges) == 3
        assert ranges[0].format_measures() == "Comp. 1–5"
        assert ranges[0].start_seconds == pytest.approx(0.0)
        assert ranges[0].end_seconds == pytest.approx(10.0)
        assert ranges[1].format_measures() == "Comp. 6–10"
        assert ranges[1].start_seconds == pytest.approx(10.0)
        assert ranges[1].end_seconds == pytest.approx(20.0)
        assert ranges[2].format_measures() == "Comp. 11"
        assert ranges[2].end_seconds == pytest.approx(22.0)

    def test_clone_and_duplicate_generate_distinct_ids(self) -> None:
        original = Song(
            name="Estudio",
            blocks=[IntervalBlock(label="A", measures=4, bpm=100.0)],
        )
        copy = original.duplicate()

        assert copy.id != original.id
        assert copy.name == "Estudio (copia)"
        assert copy.blocks[0].id != original.blocks[0].id
        assert copy.blocks[0].bpm == 100.0

    def test_serialization_roundtrip(self) -> None:
        song = Song(
            name="Sonata",
            blocks=[
                IntervalBlock(
                    label="Exposición",
                    measures=8,
                    time_signature=TimeSignature(6, 8),
                    bpm=72.0,
                    subdivision=SubdivisionId.EIGHTH.value,
                    compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
                )
            ],
        )
        restored = Song.from_dict(song.to_dict())
        assert restored == song

        settings = AppSettings(
            timbre=Timbre.MECHANICAL,
            volume=0.65,
            count_in_measures=2,
            sidebar_collapsed=True,
        )
        assert AppSettings.from_dict(settings.to_dict()) == settings

    def test_validations(self) -> None:
        with pytest.raises(ValueError):
            Song(name="   ")
        with pytest.raises(ValueError):
            IntervalBlock(measures=0)
        with pytest.raises(ValueError):
            IntervalBlock(bpm=10.0)
        with pytest.raises(ValueError):
            IntervalBlock(subdivision="inexistente")
        with pytest.raises(ValueError):
            AppSettings(volume=1.5)
        with pytest.raises(ValueError):
            AppSettings(count_in_measures=-1)

    def test_format_duration_hours_and_minutes(self) -> None:
        assert format_duration(0) == "00:00"
        assert format_duration(125.4) == "02:05"
        assert format_duration(3661) == "1:01:01"
