"""Generador de línea de tiempo musical sin drift basado en reloj absoluto de muestras.

Cada evento se calcula analíticamente en segundos (`float64`) desde el inicio
de su bloque y se proyecta a `sample_index` entero (`int(round(t * sample_rate))`).
Al no acumular redondeos paso a paso, el error máximo respecto al tiempo teórico
permanece acotado a <= 0.5 muestras (~0.011 ms a 44,100 Hz) incluso en obras
de más de una hora con múltiples cambios de tempo y compás.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field

from src.core.models import IntervalBlock, Song
from src.core.music import SUBDIVISIONS, AccentLevel, SubdivisionId, TimeSignature

DEFAULT_SAMPLE_RATE: int = 44_100


@dataclass(frozen=True, slots=True)
class TimelineEvent:
    """Evento rítmico posicionado con precisión de muestra en la línea de tiempo."""

    sample_index: int
    time_seconds: float
    accent: AccentLevel
    is_count_in: bool
    block_index: int
    block_label: str
    measure_number: int
    beat_number: int
    beats_per_measure: int
    sub_index: int
    steps_per_beat: int
    bpm: float
    time_signature: TimeSignature


@dataclass(frozen=True)
class Timeline:
    """Secuencia inmutable de eventos en muestras lista para audio en vivo u offline."""

    sample_rate: int
    events: tuple[TimelineEvent, ...]
    total_samples: int
    total_duration_seconds: float
    count_in_samples: int
    start_block_index: int
    count_in_measures: int
    _sample_indices: tuple[int, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "_sample_indices",
            tuple(event.sample_index for event in self.events),
        )

    def event_at_or_before(self, sample_index: int) -> TimelineEvent | None:
        """Devuelve el evento activo en `sample_index` (O(log N)), o None si aún no inició."""
        if not self.events or sample_index < 0:
            return None
        idx = bisect_right(self._sample_indices, sample_index) - 1
        if idx < 0:
            return None
        return self.events[idx]

    def events_in_range(
        self, start_sample: int, end_sample: int
    ) -> tuple[TimelineEvent, ...]:
        """Devuelve los eventos con `start_sample <= event.sample_index < end_sample`."""
        if end_sample <= start_sample or not self.events:
            return ()
        left = bisect_left(self._sample_indices, start_sample)
        right = bisect_left(self._sample_indices, end_sample)
        return self.events[left:right]


def _append_block_events(
    events: list[TimelineEvent],
    *,
    block: IntervalBlock,
    block_index: int,
    measures_count: int,
    first_measure_number: int,
    block_start_seconds: float,
    sample_rate: int,
    is_count_in: bool,
) -> float:
    """Agrega los eventos de un tramo (bloque real o count-in) y devuelve el tiempo final."""
    if is_count_in:
        # El count-in marca siempre el pulso principal del bloque de inicio para
        # ofrecer una entrada clara y libre de ruido de subdivisiones.
        pattern = SUBDIVISIONS.build_pattern(
            subdivision_key=SubdivisionId.BEAT.value,
            time_signature=block.time_signature,
            compound_bpm_unit=block.compound_bpm_unit,
        )
    else:
        pattern = block.measure_pattern()

    sec_per_measure = block.seconds_per_measure()
    total_steps = pattern.total_steps

    for measure_offset in range(measures_count):
        measure_number = first_measure_number + measure_offset
        for step in pattern.steps:
            event_time = block_start_seconds + (
                float(measure_offset) + (float(step.step_index) / float(total_steps))
            ) * sec_per_measure
            sample_idx = int(round(event_time * sample_rate))

            events.append(
                TimelineEvent(
                    sample_index=sample_idx,
                    time_seconds=event_time,
                    accent=step.accent,
                    is_count_in=is_count_in,
                    block_index=block_index,
                    block_label=block.label,
                    measure_number=measure_number,
                    beat_number=step.beat_number,
                    beats_per_measure=pattern.beats_per_measure,
                    sub_index=step.sub_index,
                    steps_per_beat=pattern.steps_per_beat,
                    bpm=block.bpm,
                    time_signature=block.time_signature,
                )
            )

    return block_start_seconds + float(measures_count) * sec_per_measure


def build_timeline(
    song: Song,
    *,
    start_block_index: int = 0,
    count_in_measures: int = 0,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> Timeline:
    """Construye la línea de tiempo exacta en muestras para una canción.

    Parámetros:
    - song: canción con uno o más bloques de intervalos.
    - start_block_index: índice 0-based del bloque desde el cual iniciar.
    - count_in_measures: cantidad de compases previos de conteo (>= 0).
    - sample_rate: frecuencia de muestreo en Hz (por defecto 44,100 Hz).
    """
    if not song.blocks:
        raise ValueError("La canción no tiene bloques de intervalos para reproducir.")
    if not (0 <= start_block_index < len(song.blocks)):
        raise ValueError(
            f"Índice de bloque inicial fuera de rango: {start_block_index} "
            f"(bloques disponibles: {len(song.blocks)})."
        )
    if not isinstance(count_in_measures, int) or count_in_measures < 0:
        raise ValueError(
            f"count_in_measures debe ser un entero >= 0 (recibido: {count_in_measures!r})."
        )
    if not isinstance(sample_rate, int) or sample_rate <= 0:
        raise ValueError(
            f"sample_rate debe ser un entero > 0 (recibido: {sample_rate!r})."
        )

    events: list[TimelineEvent] = []
    cursor_seconds = 0.0
    start_block = song.blocks[start_block_index]

    # 1. Compases de count-in (si están habilitados), numerados en cuenta regresiva (-N .. -1).
    if count_in_measures > 0:
        cursor_seconds = _append_block_events(
            events,
            block=start_block,
            block_index=start_block_index,
            measures_count=count_in_measures,
            first_measure_number=-count_in_measures,
            block_start_seconds=cursor_seconds,
            sample_rate=sample_rate,
            is_count_in=True,
        )
        count_in_samples = int(round(cursor_seconds * sample_rate))
    else:
        count_in_samples = 0

    # 2. Compás global 1-based correspondiente al bloque inicial.
    global_measure = 1 + sum(b.measures for b in song.blocks[:start_block_index])

    # 3. Bloques reales desde start_block_index hasta el final de la canción.
    for idx in range(start_block_index, len(song.blocks)):
        block = song.blocks[idx]
        cursor_seconds = _append_block_events(
            events,
            block=block,
            block_index=idx,
            measures_count=block.measures,
            first_measure_number=global_measure,
            block_start_seconds=cursor_seconds,
            sample_rate=sample_rate,
            is_count_in=False,
        )
        global_measure += block.measures

    total_samples = int(round(cursor_seconds * sample_rate))

    return Timeline(
        sample_rate=sample_rate,
        events=tuple(events),
        total_samples=total_samples,
        total_duration_seconds=cursor_seconds,
        count_in_samples=count_in_samples,
        start_block_index=start_block_index,
        count_in_measures=count_in_measures,
    )
