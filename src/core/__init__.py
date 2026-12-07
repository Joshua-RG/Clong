"""Núcleo de dominio musical, línea de tiempo y resolución de rutas."""

from src.core.models import (
    MAX_BPM,
    MIN_BPM,
    AppSettings,
    BlockRange,
    IntervalBlock,
    Song,
    Timbre,
    format_duration,
)
from src.core.music import (
    PRESET_TIME_SIGNATURES,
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
from src.core.timeline import (
    DEFAULT_SAMPLE_RATE,
    Timeline,
    TimelineEvent,
    build_timeline,
)

__all__ = [
    "AccentLevel",
    "AppSettings",
    "BlockRange",
    "CompoundBpmUnit",
    "DEFAULT_SAMPLE_RATE",
    "IntervalBlock",
    "MAX_BPM",
    "MIN_BPM",
    "MeasurePattern",
    "MeasureStep",
    "PRESET_TIME_SIGNATURES",
    "SUBDIVISIONS",
    "Song",
    "SubdivisionId",
    "SubdivisionRegistry",
    "SubdivisionSpec",
    "Timbre",
    "TimeSignature",
    "Timeline",
    "TimelineEvent",
    "build_timeline",
    "format_duration",
]
