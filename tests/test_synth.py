"""Pruebas unitarias para el sintetizador DSP procedural de timbres."""

from __future__ import annotations

import numpy as np
import pytest

from src.audio.synth import build_all_sound_banks, build_sound_bank
from src.core.models import Timbre
from src.core.music import AccentLevel
from src.core.timeline import DEFAULT_SAMPLE_RATE


@pytest.mark.parametrize("timbre", list(Timbre))
class TestSoundBankIntegrity:
    def test_buffers_are_valid_float32_without_clipping_or_edge_clicks(
        self, timbre: Timbre
    ) -> None:
        bank = build_sound_bank(timbre, sample_rate=DEFAULT_SAMPLE_RATE)
        assert bank.timbre == timbre
        assert bank.sample_rate == DEFAULT_SAMPLE_RATE

        for is_count_in in (False, True):
            for accent in AccentLevel:
                buf = bank.get_sample(accent, is_count_in=is_count_in)
                assert isinstance(buf, np.ndarray)
                assert buf.ndim == 1
                assert buf.dtype == np.float32
                assert buf.size >= 100
                assert np.all(np.isfinite(buf))

                # Sin clipping (margen <= 0.98) y con señal audible.
                peak = float(np.max(np.abs(buf)))
                assert 0.1 < peak <= 0.98

                # Extremos suaves en cero para evitar clics de recorte.
                assert abs(float(buf[0])) < 1e-6
                assert abs(float(buf[-1])) < 1e-6

    def test_accent_hierarchy_downbeat_gt_beat_gt_sub_beat(
        self, timbre: Timbre
    ) -> None:
        bank = build_sound_bank(timbre)

        for is_count_in in (False, True):
            p_down = float(np.max(np.abs(bank.get_sample(AccentLevel.DOWNBEAT, is_count_in))))
            p_beat = float(np.max(np.abs(bank.get_sample(AccentLevel.BEAT, is_count_in))))
            p_sub = float(np.max(np.abs(bank.get_sample(AccentLevel.SUB_BEAT, is_count_in))))

            assert p_down > p_beat > p_sub

    def test_count_in_is_sonically_distinct_from_real_beats(
        self, timbre: Timbre
    ) -> None:
        bank = build_sound_bank(timbre)
        for accent in AccentLevel:
            real = bank.get_sample(accent, is_count_in=False)
            ci = bank.get_sample(accent, is_count_in=True)
            min_len = min(real.size, ci.size)
            assert not np.allclose(real[:min_len], ci[:min_len], atol=1e-2)

    def test_synthesis_is_deterministic(self, timbre: Timbre) -> None:
        bank_a = build_sound_bank(timbre)
        bank_b = build_sound_bank(timbre)

        for is_count_in in (False, True):
            for accent in AccentLevel:
                assert np.array_equal(
                    bank_a.get_sample(accent, is_count_in),
                    bank_b.get_sample(accent, is_count_in),
                )


def test_all_three_timbres_produce_distinct_waveforms() -> None:
    banks = build_all_sound_banks()
    assert set(banks.keys()) == {Timbre.WOOD, Timbre.MECHANICAL, Timbre.DIGITAL}

    wood = banks[Timbre.WOOD].downbeat
    mech = banks[Timbre.MECHANICAL].downbeat
    dig = banks[Timbre.DIGITAL].downbeat

    for a, b in ((wood, mech), (wood, dig), (mech, dig)):
        min_len = min(a.size, b.size)
        assert not np.allclose(a[:min_len], b[:min_len], atol=1e-2)


def test_invalid_sample_rate_raises() -> None:
    with pytest.raises(ValueError):
        build_sound_bank(Timbre.WOOD, sample_rate=0)
    with pytest.raises(ValueError):
        build_sound_bank(Timbre.DIGITAL, sample_rate=-44100)
