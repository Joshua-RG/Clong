"""Síntesis DSP procedural de los timbres del metrónomo Clong (sin archivos .wav).

Genera buffers mono `float32` deterministas y libres de clipping para los tres
timbres (`Madera`, `Mecánico`, `Digital`), con jerarquía sonora de 3 niveles
(`DOWNBEAT` > `BEAT` > `SUB_BEAT`) y una variación diferenciada para `count-in`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.core.models import Timbre
from src.core.music import AccentLevel
from src.core.timeline import DEFAULT_SAMPLE_RATE


@dataclass(frozen=True)
class SoundBank:
    """Conjunto pre-sintetizado de clics listo para consulta O(1) en el callback de audio."""

    timbre: Timbre
    sample_rate: int
    downbeat: np.ndarray
    beat: np.ndarray
    sub_beat: np.ndarray
    count_in_downbeat: np.ndarray
    count_in_beat: np.ndarray
    count_in_sub_beat: np.ndarray

    def get_sample(
        self, accent: AccentLevel, is_count_in: bool = False
    ) -> np.ndarray:
        """Devuelve el buffer mono `float32` correspondiente al acento y fase."""
        if is_count_in:
            if accent == AccentLevel.DOWNBEAT:
                return self.count_in_downbeat
            if accent == AccentLevel.BEAT:
                return self.count_in_beat
            return self.count_in_sub_beat

        if accent == AccentLevel.DOWNBEAT:
            return self.downbeat
        if accent == AccentLevel.BEAT:
            return self.beat
        return self.sub_beat


def _time_axis(duration_s: float, sample_rate: int) -> np.ndarray:
    num_samples = max(8, int(round(duration_s * sample_rate)))
    return np.arange(num_samples, dtype=np.float64) / float(sample_rate)


def _triangle_wave(phase_rad: np.ndarray) -> np.ndarray:
    """Onda triangular continua en [-1, 1] a partir de fase en radianes."""
    return (2.0 / np.pi) * np.arcsin(np.sin(phase_rad))


def _finalize_click(
    signal: np.ndarray,
    sample_rate: int,
    target_peak: float,
    attack_ms: float = 0.6,
    release_ms: float = 2.5,
) -> np.ndarray:
    """Elimina DC, aplica rampas anti-clic en extremos, normaliza y convierte a float32."""
    out = signal.astype(np.float64, copy=True)
    n = out.size

    # Rampa de ataque suave (raised-cosine) para garantizar inicio en 0.0 sin pop.
    attack_samples = min(n // 4, max(2, int(round((attack_ms / 1000.0) * sample_rate))))
    attack_env = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, attack_samples)))
    out[:attack_samples] *= attack_env

    # Rampa de salida suave para garantizar fin exacto en 0.0 sin clic de recorte.
    release_samples = min(n // 2, max(2, int(round((release_ms / 1000.0) * sample_rate))))
    release_env = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, release_samples)))
    out[-release_samples:] *= release_env

    # Forzar extremos exactamente en cero y normalizar al pico objetivo con margen seguro.
    out[0] = 0.0
    out[-1] = 0.0

    peak = float(np.max(np.abs(out)))
    if peak > 0.0:
        out *= target_peak / peak

    return np.clip(out, -0.98, 0.98).astype(np.float32)


def _synth_wood(
    base_freq: float,
    peak: float,
    duration_s: float,
    decay_s: float,
    sample_rate: int,
    *,
    hollow_count_in: bool = False,
) -> np.ndarray:
    """Woodblock cálido: resonancia fundamental + parciales inarmónicos + golpe de baqueta."""
    t = _time_axis(duration_s, sample_rate)

    # Pequeña caída de tono en los primeros milisegundos simulando el impacto de madera.
    pitch_sweep = 1.0 + 0.055 * np.exp(-t / 0.0018)
    phase_f0 = 2.0 * np.pi * base_freq * np.cumsum(pitch_sweep) / float(sample_rate)

    env_main = np.exp(-t / decay_s)
    env_overtone = np.exp(-t / (decay_s * 0.45))
    env_knock = np.exp(-t / 0.0014)

    if hollow_count_in:
        # Carácter más seco y agudo tipo baqueta ("rimstick") para diferenciar el count-in.
        body = (
            0.70 * np.sin(phase_f0) * env_main
            + 0.42 * np.sin(phase_f0 * 1.62) * env_overtone
            + 0.22 * np.sin(phase_f0 * 2.91) * env_overtone
        )
    else:
        body = (
            1.00 * np.sin(phase_f0) * env_main
            + 0.34 * np.sin(phase_f0 * 1.48) * env_overtone
            + 0.14 * np.sin(phase_f0 * 2.76) * env_overtone
        )

    # Transitorio corto del golpe de baqueta (determinista).
    rng = np.random.default_rng(int(round(base_freq * 100)) + (17 if hollow_count_in else 0))
    noise = rng.standard_normal(t.size)
    # Suavizado simple de 3 puntos para evitar brillo metálico excesivo en el golpe.
    kernel = np.array([0.25, 0.5, 0.25], dtype=np.float64)
    warm_noise = np.convolve(noise, kernel, mode="same")
    mallet = 0.22 * warm_noise * env_knock

    return _finalize_click(
        body + mallet,
        sample_rate=sample_rate,
        target_peak=peak,
        attack_ms=0.4,
        release_ms=3.0,
    )


def _synth_mechanical(
    click_freq: float,
    box_freq: float,
    peak: float,
    duration_s: float,
    sample_rate: int,
    *,
    bell_accent: bool = False,
    count_in: bool = False,
) -> np.ndarray:
    """Clic seco estilo metrónomo clásico mecánico de péndulo (Wittner)."""
    t = _time_axis(duration_s, sample_rate)
    rng = np.random.default_rng(int(round(click_freq * 10 + box_freq)) + (99 if count_in else 0))

    # Impulso seco del mecanismo de escape + resonancia breve de la caja.
    raw_noise = rng.standard_normal(t.size)
    # Filtro pasa-altos simple (diferencia de primer orden) para filo mecánico seco.
    crisp_noise = np.diff(raw_noise, prepend=0.0)
    snap = 0.45 * crisp_noise * np.exp(-t / 0.0012)

    resonator = (
        0.85 * np.sin(2.0 * np.pi * click_freq * t) * np.exp(-t / 0.0032)
        + 0.45 * np.sin(2.0 * np.pi * box_freq * t) * np.exp(-t / 0.0055)
    )

    signal = snap + resonator

    if bell_accent:
        # Sutil timbre metálico clásico en el Tiempo 1 (estilo campana de metrónomo).
        bell = 0.26 * np.sin(2.0 * np.pi * (click_freq * 1.42) * t) * np.exp(-t / 0.014)
        signal = signal + bell

    if count_in:
        # Doble resonancia alta y seca que distingue claramente el conteo previo.
        rim = 0.35 * np.sin(2.0 * np.pi * (click_freq * 1.35) * t) * np.exp(-t / 0.004)
        signal = signal + rim

    return _finalize_click(
        signal,
        sample_rate=sample_rate,
        target_peak=peak,
        attack_ms=0.25,
        release_ms=2.0,
    )


def _synth_digital(
    freq: float,
    peak: float,
    duration_s: float,
    decay_s: float,
    sample_rate: int,
    *,
    count_in: bool = False,
) -> np.ndarray:
    """Beep digital limpio (senoidal + ligera triangular) con envolvente suave anti-clic."""
    t = _time_axis(duration_s, sample_rate)
    phase = 2.0 * np.pi * freq * t

    if count_in:
        # Onda más brillante y corta con quinta justa superior sutil para count-in.
        wave = (
            0.70 * np.sin(phase)
            + 0.20 * _triangle_wave(phase)
            + 0.15 * np.sin(phase * 1.5)
        )
    else:
        wave = 0.80 * np.sin(phase) + 0.20 * _triangle_wave(phase)

    env = np.exp(-t / decay_s)
    return _finalize_click(
        wave * env,
        sample_rate=sample_rate,
        target_peak=peak,
        attack_ms=1.2,
        release_ms=4.0,
    )


def build_sound_bank(
    timbre: Timbre, sample_rate: int = DEFAULT_SAMPLE_RATE
) -> SoundBank:
    """Sintetiza el banco completo de clics para un timbre y frecuencia de muestreo."""
    if not isinstance(sample_rate, int) or sample_rate <= 0:
        raise ValueError(f"sample_rate debe ser un entero > 0 (recibido: {sample_rate!r}).")

    if timbre == Timbre.WOOD:
        return SoundBank(
            timbre=timbre,
            sample_rate=sample_rate,
            downbeat=_synth_wood(1180.0, 0.85, 0.044, 0.011, sample_rate),
            beat=_synth_wood(840.0, 0.62, 0.040, 0.010, sample_rate),
            sub_beat=_synth_wood(660.0, 0.36, 0.032, 0.008, sample_rate),
            count_in_downbeat=_synth_wood(
                1620.0, 0.78, 0.034, 0.0075, sample_rate, hollow_count_in=True
            ),
            count_in_beat=_synth_wood(
                1340.0, 0.56, 0.030, 0.0070, sample_rate, hollow_count_in=True
            ),
            count_in_sub_beat=_synth_wood(
                1080.0, 0.34, 0.026, 0.0060, sample_rate, hollow_count_in=True
            ),
        )

    if timbre == Timbre.MECHANICAL:
        return SoundBank(
            timbre=timbre,
            sample_rate=sample_rate,
            downbeat=_synth_mechanical(
                3100.0, 1450.0, 0.85, 0.032, sample_rate, bell_accent=True
            ),
            beat=_synth_mechanical(2300.0, 1050.0, 0.62, 0.022, sample_rate),
            sub_beat=_synth_mechanical(1750.0, 880.0, 0.34, 0.016, sample_rate),
            count_in_downbeat=_synth_mechanical(
                3750.0, 1850.0, 0.76, 0.022, sample_rate, count_in=True
            ),
            count_in_beat=_synth_mechanical(
                3050.0, 1520.0, 0.54, 0.018, sample_rate, count_in=True
            ),
            count_in_sub_beat=_synth_mechanical(
                2450.0, 1250.0, 0.32, 0.014, sample_rate, count_in=True
            ),
        )

    if timbre == Timbre.DIGITAL:
        return SoundBank(
            timbre=timbre,
            sample_rate=sample_rate,
            downbeat=_synth_digital(1760.0, 0.80, 0.042, 0.016, sample_rate),
            beat=_synth_digital(1174.66, 0.58, 0.038, 0.014, sample_rate),
            sub_beat=_synth_digital(880.0, 0.34, 0.030, 0.011, sample_rate),
            count_in_downbeat=_synth_digital(
                2349.32, 0.72, 0.032, 0.011, sample_rate, count_in=True
            ),
            count_in_beat=_synth_digital(
                1567.98, 0.52, 0.028, 0.010, sample_rate, count_in=True
            ),
            count_in_sub_beat=_synth_digital(
                1318.51, 0.30, 0.024, 0.009, sample_rate, count_in=True
            ),
        )

    raise ValueError(f"Timbre no soportado: {timbre!r}.")


def build_all_sound_banks(
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> dict[Timbre, SoundBank]:
    """Pre-sintetiza los tres timbres para cambios instantáneos sin latencia."""
    return {timbre: build_sound_bank(timbre, sample_rate=sample_rate) for timbre in Timbre}
