"""Métrica musical, firmas de compás y sistema extensible de subdivisiones.

Este módulo define la teoría rítmica pura de Clong, completamente desacoplada
del motor de audio y de la interfaz gráfica.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum
from typing import Callable

VALID_DENOMINATORS: tuple[int, ...] = (1, 2, 4, 8, 16, 32)


class AccentLevel(IntEnum):
    """Jerarquía sonora de 3 niveles para los eventos de un compás."""

    SUB_BEAT = 1  # Subdivisión (tono suave)
    BEAT = 2      # Pulso principal (tono medio)
    DOWNBEAT = 3  # Tiempo 1 del compás (acento fuerte)


class CompoundBpmUnit(str, Enum):
    """Unidad rítmica que marca el BPM en compases compuestos (6/8, 9/8, 12/8)."""

    DOTTED_QUARTER = "dotted_quarter"
    EIGHTH = "eighth"

    @property
    def display_name(self) -> str:
        labels = {
            CompoundBpmUnit.DOTTED_QUARTER: "Negra con puntillo (♩.)",
            CompoundBpmUnit.EIGHTH: "Corchea (♪)",
        }
        return labels[self]


class SubdivisionId(str, Enum):
    """Identificadores de subdivisiones integradas en la primera versión."""

    BEAT = "beat"
    EIGHTH = "eighth"


@dataclass(frozen=True)
class TimeSignature:
    """Firma de compás musical (ej. 4/4, 3/4, 6/8, 12/8)."""

    numerator: int
    denominator: int

    def __post_init__(self) -> None:
        if not isinstance(self.numerator, int) or self.numerator < 1:
            raise ValueError(
                f"El numerador del compás debe ser un entero >= 1 (recibido: {self.numerator!r})."
            )
        if not isinstance(self.denominator, int) or self.denominator not in VALID_DENOMINATORS:
            raise ValueError(
                f"El denominador del compás debe pertenecer a {VALID_DENOMINATORS} "
                f"(recibido: {self.denominator!r})."
            )

    @property
    def is_compound(self) -> bool:
        """Retorna True para compases compuestos clásicos (6/8, 9/8, 12/8, etc.)."""
        return (
            self.denominator == 8
            and self.numerator >= 6
            and self.numerator % 3 == 0
        )

    @property
    def compound_groups(self) -> int:
        """Cantidad de grupos ternarios en un compás compuesto (2 en 6/8, 3 en 9/8, 4 en 12/8)."""
        if not self.is_compound:
            return self.numerator
        return self.numerator // 3

    def bpm_pulses_per_measure(
        self, compound_bpm_unit: CompoundBpmUnit = CompoundBpmUnit.DOTTED_QUARTER
    ) -> int:
        """Cantidad de pulsos de referencia (al BPM configurado) contenidos en un compás."""
        if self.is_compound:
            if compound_bpm_unit == CompoundBpmUnit.DOTTED_QUARTER:
                return self.compound_groups
            return self.numerator
        return self.numerator

    def seconds_per_measure(
        self,
        bpm: float,
        compound_bpm_unit: CompoundBpmUnit = CompoundBpmUnit.DOTTED_QUARTER,
    ) -> float:
        """Duración exacta de un compás en segundos (float64)."""
        if bpm <= 0:
            raise ValueError(f"El BPM debe ser mayor que 0 (recibido: {bpm!r}).")
        pulses = self.bpm_pulses_per_measure(compound_bpm_unit)
        return float(pulses) * (60.0 / float(bpm))

    def __str__(self) -> str:
        return f"{self.numerator}/{self.denominator}"

    @classmethod
    def parse(cls, value: str) -> TimeSignature:
        """Crea un TimeSignature a partir de texto con formato 'N/D' (ej. '6/8')."""
        if not isinstance(value, str) or "/" not in value:
            raise ValueError(f"Formato de compás inválido: {value!r}. Usa 'N/D', ej. '4/4'.")
        parts = value.strip().split("/")
        if len(parts) != 2:
            raise ValueError(f"Formato de compás inválido: {value!r}. Usa 'N/D', ej. '4/4'.")
        try:
            numerator = int(parts[0].strip())
            denominator = int(parts[1].strip())
        except ValueError as exc:
            raise ValueError(
                f"Numerador y denominador deben ser enteros en {value!r}."
            ) from exc
        return cls(numerator=numerator, denominator=denominator)


PRESET_TIME_SIGNATURES: tuple[TimeSignature, ...] = (
    TimeSignature(2, 4),
    TimeSignature(3, 4),
    TimeSignature(4, 4),
    TimeSignature(6, 8),
    TimeSignature(9, 8),
    TimeSignature(12, 8),
)


@dataclass(frozen=True)
class MeasureStep:
    """Evento rítmico individual dentro de un compás."""

    step_index: int        # Índice 0-based dentro del compás (0 .. total_steps - 1)
    beat_number: int       # Pulso visual 1-based al que pertenece (1 .. beats_per_measure)
    sub_index: int         # Índice 0-based de subdivisión dentro del pulso
    accent: AccentLevel    # Jerarquía de acentuación (DOWNBEAT, BEAT, SUB_BEAT)


@dataclass(frozen=True)
class MeasurePattern:
    """Patrón completo de eventos de un compás para una métrica y subdivisión dadas."""

    time_signature: TimeSignature
    compound_bpm_unit: CompoundBpmUnit
    subdivision_key: str
    beats_per_measure: int
    steps_per_beat: int
    steps: tuple[MeasureStep, ...]

    @property
    def total_steps(self) -> int:
        return len(self.steps)


PatternBuilder = Callable[[TimeSignature, CompoundBpmUnit], MeasurePattern]


@dataclass(frozen=True)
class SubdivisionSpec:
    """Especificación extensible de una subdivisión rítmica."""

    key: str
    label: str
    description: str
    build_pattern: PatternBuilder


def _build_beat_pattern(
    time_signature: TimeSignature,
    compound_bpm_unit: CompoundBpmUnit,
) -> MeasurePattern:
    """Patrón de pulso base (negra/pulso principal o corchea en modo compuesto lento)."""
    if time_signature.is_compound and compound_bpm_unit == CompoundBpmUnit.EIGHTH:
        # El usuario indicó explícitamente BPM = Corchea: suena cada corchea al BPM
        # configurado, preservando la acentuación ternaria del compás compuesto.
        steps: list[MeasureStep] = []
        for idx in range(time_signature.numerator):
            if idx == 0:
                accent = AccentLevel.DOWNBEAT
            elif idx % 3 == 0:
                accent = AccentLevel.BEAT
            else:
                accent = AccentLevel.SUB_BEAT
            steps.append(
                MeasureStep(
                    step_index=idx,
                    beat_number=idx + 1,
                    sub_index=0,
                    accent=accent,
                )
            )
        return MeasurePattern(
            time_signature=time_signature,
            compound_bpm_unit=compound_bpm_unit,
            subdivision_key=SubdivisionId.BEAT.value,
            beats_per_measure=time_signature.numerator,
            steps_per_beat=1,
            steps=tuple(steps),
        )

    beats = (
        time_signature.compound_groups
        if time_signature.is_compound
        else time_signature.numerator
    )
    steps = [
        MeasureStep(
            step_index=idx,
            beat_number=idx + 1,
            sub_index=0,
            accent=AccentLevel.DOWNBEAT if idx == 0 else AccentLevel.BEAT,
        )
        for idx in range(beats)
    ]
    return MeasurePattern(
        time_signature=time_signature,
        compound_bpm_unit=compound_bpm_unit,
        subdivision_key=SubdivisionId.BEAT.value,
        beats_per_measure=beats,
        steps_per_beat=1,
        steps=tuple(steps),
    )


def _build_eighth_pattern(
    time_signature: TimeSignature,
    compound_bpm_unit: CompoundBpmUnit,
) -> MeasurePattern:
    """Patrón subdividido a corcheas respetando compases simples y compuestos."""
    if time_signature.is_compound:
        if compound_bpm_unit == CompoundBpmUnit.EIGHTH:
            # En modo BPM = Corchea el pulso base ya marca todas las corcheas.
            base = _build_beat_pattern(time_signature, compound_bpm_unit)
            return MeasurePattern(
                time_signature=base.time_signature,
                compound_bpm_unit=base.compound_bpm_unit,
                subdivision_key=SubdivisionId.EIGHTH.value,
                beats_per_measure=base.beats_per_measure,
                steps_per_beat=1,
                steps=base.steps,
            )

        # Compás compuesto con BPM = Negra con puntillo: cada pulso se divide en 3 corcheas.
        beats = time_signature.compound_groups
        steps_per_beat = 3
        steps: list[MeasureStep] = []
        step_idx = 0
        for beat_idx in range(beats):
            for sub_idx in range(steps_per_beat):
                if beat_idx == 0 and sub_idx == 0:
                    accent = AccentLevel.DOWNBEAT
                elif sub_idx == 0:
                    accent = AccentLevel.BEAT
                else:
                    accent = AccentLevel.SUB_BEAT
                steps.append(
                    MeasureStep(
                        step_index=step_idx,
                        beat_number=beat_idx + 1,
                        sub_index=sub_idx,
                        accent=accent,
                    )
                )
                step_idx += 1
        return MeasurePattern(
            time_signature=time_signature,
            compound_bpm_unit=compound_bpm_unit,
            subdivision_key=SubdivisionId.EIGHTH.value,
            beats_per_measure=beats,
            steps_per_beat=steps_per_beat,
            steps=tuple(steps),
        )

    # Compás simple: cuántas corcheas caben en cada pulso (2 en X/4, 4 en X/2, 1 en X/8+).
    steps_per_beat = max(1, 8 // time_signature.denominator)
    beats = time_signature.numerator
    steps = []
    step_idx = 0
    for beat_idx in range(beats):
        for sub_idx in range(steps_per_beat):
            if beat_idx == 0 and sub_idx == 0:
                accent = AccentLevel.DOWNBEAT
            elif sub_idx == 0:
                accent = AccentLevel.BEAT
            else:
                accent = AccentLevel.SUB_BEAT
            steps.append(
                MeasureStep(
                    step_index=step_idx,
                    beat_number=beat_idx + 1,
                    sub_index=sub_idx,
                    accent=accent,
                )
            )
            step_idx += 1

    return MeasurePattern(
        time_signature=time_signature,
        compound_bpm_unit=compound_bpm_unit,
        subdivision_key=SubdivisionId.EIGHTH.value,
        beats_per_measure=beats,
        steps_per_beat=steps_per_beat,
        steps=tuple(steps),
    )


class SubdivisionRegistry:
    """Registro extensible de subdivisiones rítmicas.

    Permite añadir en el futuro tresillos, semicorcheas o patrones personalizados
    sin modificar el motor de audio ni el generador de línea de tiempo.
    """

    def __init__(self) -> None:
        self._specs: dict[str, SubdivisionSpec] = {}

    def register(self, spec: SubdivisionSpec) -> None:
        if not spec.key or not spec.key.strip():
            raise ValueError("La clave de subdivisión no puede estar vacía.")
        self._specs[spec.key] = spec

    def get(self, key: str) -> SubdivisionSpec:
        if key not in self._specs:
            available = ", ".join(self._specs.keys())
            raise ValueError(
                f"Subdivisión desconocida: {key!r}. Disponibles: {available}."
            )
        return self._specs[key]

    def exists(self, key: str) -> bool:
        return key in self._specs

    def list_all(self) -> tuple[SubdivisionSpec, ...]:
        return tuple(self._specs.values())

    def build_pattern(
        self,
        subdivision_key: str,
        time_signature: TimeSignature,
        compound_bpm_unit: CompoundBpmUnit = CompoundBpmUnit.DOTTED_QUARTER,
    ) -> MeasurePattern:
        spec = self.get(subdivision_key)
        return spec.build_pattern(time_signature, compound_bpm_unit)


SUBDIVISIONS = SubdivisionRegistry()
SUBDIVISIONS.register(
    SubdivisionSpec(
        key=SubdivisionId.BEAT.value,
        label="Pulso",
        description="Pulso base del compás (negra / pulso principal).",
        build_pattern=_build_beat_pattern,
    )
)
SUBDIVISIONS.register(
    SubdivisionSpec(
        key=SubdivisionId.EIGHTH.value,
        label="Corcheas",
        description="Subdivisión a corcheas (2 por pulso en compás simple, 3 en compuesto).",
        build_pattern=_build_eighth_pattern,
    )
)
