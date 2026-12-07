"""Modelos de dominio de Clong: canciones, bloques de intervalos y preferencias."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4

from src.core.music import (
    SUBDIVISIONS,
    CompoundBpmUnit,
    MeasurePattern,
    SubdivisionId,
    TimeSignature,
)

MIN_BPM: float = 20.0
MAX_BPM: float = 400.0


class Timbre(str, Enum):
    """Timbres sintetizados proceduralmente disponibles en Clong."""

    WOOD = "wood"
    MECHANICAL = "mechanical"
    DIGITAL = "digital"

    @property
    def display_name(self) -> str:
        labels = {
            Timbre.WOOD: "Madera",
            Timbre.MECHANICAL: "Mecánico",
            Timbre.DIGITAL: "Digital",
        }
        return labels[self]


def format_duration(seconds: float) -> str:
    """Formatea una duración en segundos como MM:SS (o H:MM:SS si >= 1 hora)."""
    clamped = max(0, int(round(seconds)))
    hours, rem = divmod(clamped, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


@dataclass(frozen=True)
class BlockRange:
    """Rango acumulado de compases y tiempos para un bloque dentro de una canción."""

    block_index: int
    start_measure: int
    end_measure: int
    start_seconds: float
    end_seconds: float

    @property
    def duration_seconds(self) -> float:
        return self.end_seconds - self.start_seconds

    def format_measures(self) -> str:
        if self.start_measure == self.end_measure:
            return f"Comp. {self.start_measure}"
        return f"Comp. {self.start_measure}–{self.end_measure}"


@dataclass
class IntervalBlock:
    """Bloque consecutivo de compases con su propia métrica, BPM y subdivisión."""

    measures: int = 4
    time_signature: TimeSignature = field(default_factory=lambda: TimeSignature(4, 4))
    bpm: float = 120.0
    subdivision: str = SubdivisionId.BEAT.value
    compound_bpm_unit: CompoundBpmUnit = CompoundBpmUnit.DOTTED_QUARTER
    label: str = ""
    id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self) -> None:
        if isinstance(self.time_signature, str):
            self.time_signature = TimeSignature.parse(self.time_signature)
        if isinstance(self.compound_bpm_unit, str):
            self.compound_bpm_unit = CompoundBpmUnit(self.compound_bpm_unit)

        if not isinstance(self.measures, int) or self.measures < 1:
            raise ValueError(
                f"La cantidad de compases debe ser un entero >= 1 (recibido: {self.measures!r})."
            )
        self.bpm = float(self.bpm)
        if not (MIN_BPM <= self.bpm <= MAX_BPM):
            raise ValueError(
                f"El BPM debe estar entre {MIN_BPM:g} y {MAX_BPM:g} (recibido: {self.bpm!r})."
            )
        if not SUBDIVISIONS.exists(self.subdivision):
            raise ValueError(f"Subdivisión no registrada: {self.subdivision!r}.")
        self.label = self.label.strip()

    def measure_pattern(self) -> MeasurePattern:
        """Devuelve el patrón de acentos y pasos de un compás de este bloque."""
        return SUBDIVISIONS.build_pattern(
            subdivision_key=self.subdivision,
            time_signature=self.time_signature,
            compound_bpm_unit=self.compound_bpm_unit,
        )

    def seconds_per_measure(self) -> float:
        """Duración exacta en segundos de un compás de este bloque."""
        return self.time_signature.seconds_per_measure(
            bpm=self.bpm,
            compound_bpm_unit=self.compound_bpm_unit,
        )

    def duration_seconds(self) -> float:
        """Duración total exacta en segundos de todos los compases del bloque."""
        return float(self.measures) * self.seconds_per_measure()

    def clone(self) -> IntervalBlock:
        """Devuelve una copia del bloque con un nuevo identificador único."""
        return IntervalBlock(
            measures=self.measures,
            time_signature=self.time_signature,
            bpm=self.bpm,
            subdivision=self.subdivision,
            compound_bpm_unit=self.compound_bpm_unit,
            label=self.label,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "measures": self.measures,
            "time_signature": str(self.time_signature),
            "bpm": self.bpm,
            "subdivision": self.subdivision,
            "compound_bpm_unit": self.compound_bpm_unit.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IntervalBlock:
        return cls(
            id=str(data.get("id") or uuid4().hex),
            label=str(data.get("label", "")),
            measures=int(data["measures"]),
            time_signature=TimeSignature.parse(str(data["time_signature"])),
            bpm=float(data["bpm"]),
            subdivision=str(data.get("subdivision", SubdivisionId.BEAT.value)),
            compound_bpm_unit=CompoundBpmUnit(
                data.get("compound_bpm_unit", CompoundBpmUnit.DOTTED_QUARTER.value)
            ),
        )


@dataclass
class Song:
    """Partitura programada como una secuencia ordenada de bloques de intervalos."""

    name: str
    blocks: list[IntervalBlock] = field(default_factory=list)
    id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("El nombre de la canción no puede estar vacío.")

    @property
    def total_measures(self) -> int:
        return sum(block.measures for block in self.blocks)

    @property
    def total_duration_seconds(self) -> float:
        return sum(block.duration_seconds() for block in self.blocks)

    def format_duration(self) -> str:
        return format_duration(self.total_duration_seconds)

    def block_ranges(self) -> list[BlockRange]:
        """Calcula los rangos acumulados de compases y tiempos para cada bloque."""
        ranges: list[BlockRange] = []
        current_measure = 1
        current_seconds = 0.0

        for idx, block in enumerate(self.blocks):
            start_measure = current_measure
            end_measure = start_measure + block.measures - 1
            start_seconds = current_seconds
            end_seconds = start_seconds + block.duration_seconds()

            ranges.append(
                BlockRange(
                    block_index=idx,
                    start_measure=start_measure,
                    end_measure=end_measure,
                    start_seconds=start_seconds,
                    end_seconds=end_seconds,
                )
            )
            current_measure = end_measure + 1
            current_seconds = end_seconds

        return ranges

    def duplicate(self, new_name: str | None = None) -> Song:
        """Crea una copia independiente de la canción y de todos sus bloques."""
        target_name = new_name if new_name is not None else f"{self.name} (copia)"
        return Song(
            name=target_name,
            blocks=[block.clone() for block in self.blocks],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "blocks": [block.to_dict() for block in self.blocks],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Song:
        raw_blocks = data.get("blocks", [])
        return cls(
            id=str(data.get("id") or uuid4().hex),
            name=str(data["name"]),
            blocks=[IntervalBlock.from_dict(item) for item in raw_blocks],
        )


@dataclass
class AppSettings:
    """Preferencias persistentes del usuario."""

    timbre: Timbre = Timbre.WOOD
    volume: float = 0.8
    count_in_measures: int = 1
    sidebar_collapsed: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.timbre, str):
            self.timbre = Timbre(self.timbre)

        self.volume = float(self.volume)
        if not (0.0 <= self.volume <= 1.0):
            raise ValueError(
                f"El volumen debe estar entre 0.0 y 1.0 (recibido: {self.volume!r})."
            )
        if not isinstance(self.count_in_measures, int) or self.count_in_measures < 0:
            raise ValueError(
                "Los compases de count-in deben ser un entero >= 0 "
                f"(recibido: {self.count_in_measures!r})."
            )
        self.sidebar_collapsed = bool(self.sidebar_collapsed)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timbre": self.timbre.value,
            "volume": self.volume,
            "count_in_measures": self.count_in_measures,
            "sidebar_collapsed": self.sidebar_collapsed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        return cls(
            timbre=Timbre(data.get("timbre", Timbre.WOOD.value)),
            volume=float(data.get("volume", 0.8)),
            count_in_measures=int(data.get("count_in_measures", 1)),
            sidebar_collapsed=bool(data.get("sidebar_collapsed", False)),
        )
