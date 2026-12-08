"""Motor de reproducción en tiempo real guiado por reloj absoluto de muestras.

Utiliza `sounddevice.OutputStream` a 44,100 Hz sin `time.sleep()` ni timers
de UI para disparar audio. El hilo de audio avanza exclusivamente sobre un
contador absoluto de muestras (`sample_index`), mezclando buffers pre-sintetizados
desde `SoundBank` con latencia baja y cero drift acumulado.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import threading
import time
from typing import Any, Callable

import numpy as np
import sounddevice as sd

from src.audio.synth import SoundBank, build_all_sound_banks
from src.core.models import Song, Timbre
from src.core.timeline import (
    DEFAULT_SAMPLE_RATE,
    Timeline,
    TimelineEvent,
    build_timeline,
)

DEFAULT_BLOCKSIZE: int = 512


class PlaybackState(str, Enum):
    """Estado actual del motor de reproducción."""

    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"


@dataclass(frozen=True)
class PlaybackSnapshot:
    """Instantánea inmutable y thread-safe del estado del motor para la UI."""

    state: PlaybackState
    sample_index: int
    total_samples: int
    elapsed_seconds: float
    total_duration_seconds: float
    current_event: TimelineEvent | None
    timbre: Timbre
    volume: float


@dataclass
class _ActiveVoice:
    """Clic en curso cuya envolvente continúa en el siguiente bloque de audio."""

    waveform: np.ndarray
    offset: int


StreamFactory = Callable[..., Any]


class MetronomeEngine:
    """Motor de audio en vivo de alta precisión para Clong."""

    def __init__(
        self,
        *,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        blocksize: int = DEFAULT_BLOCKSIZE,
        timbre: Timbre = Timbre.WOOD,
        volume: float = 0.8,
        stream_factory: StreamFactory | None = None,
    ) -> None:
        if not isinstance(sample_rate, int) or sample_rate <= 0:
            raise ValueError(f"sample_rate debe ser > 0 (recibido: {sample_rate!r}).")
        if not isinstance(blocksize, int) or blocksize <= 0:
            raise ValueError(f"blocksize debe ser > 0 (recibido: {blocksize!r}).")

        self._sample_rate = sample_rate
        self._blocksize = blocksize
        self._stream_factory: StreamFactory = stream_factory or sd.OutputStream
        self._sound_banks: dict[Timbre, SoundBank] = build_all_sound_banks(
            sample_rate=sample_rate
        )

        self._lock = threading.Lock()
        self._state: PlaybackState = PlaybackState.STOPPED
        self._timbre: Timbre = timbre
        self._current_bank: SoundBank = self._sound_banks[timbre]
        self._volume: float = self._validate_volume(volume)

        self._timeline: Timeline | None = None
        self._sample_index: int = 0
        self._event_cursor: int = 0
        self._active_voices: list[_ActiveVoice] = []
        self._stream: Any | None = None

    @staticmethod
    def _validate_volume(volume: float) -> float:
        vol = float(volume)
        if not (0.0 <= vol <= 1.0):
            raise ValueError(f"El volumen debe estar entre 0.0 y 1.0 (recibido: {vol!r}).")
        return vol

    @property
    def sample_rate(self) -> int:
        return self._sample_rate

    @property
    def blocksize(self) -> int:
        return self._blocksize

    def set_timbre(self, timbre: Timbre) -> None:
        """Cambia el timbre de forma instantánea (incluso durante la reproducción)."""
        if timbre not in self._sound_banks:
            raise ValueError(f"Timbre no soportado: {timbre!r}.")
        with self._lock:
            self._timbre = timbre
            self._current_bank = self._sound_banks[timbre]

    def set_volume(self, volume: float) -> None:
        """Actualiza el volumen maestro [0.0, 1.0] en vivo."""
        validated = self._validate_volume(volume)
        with self._lock:
            self._volume = validated

    def play(
        self,
        song: Song,
        *,
        start_block_index: int = 0,
        count_in_measures: int = 0,
    ) -> Timeline:
        """Construye la línea de tiempo e inicia la reproducción desde el bloque indicado."""
        timeline = build_timeline(
            song,
            start_block_index=start_block_index,
            count_in_measures=count_in_measures,
            sample_rate=self._sample_rate,
        )
        self.play_timeline(timeline)
        return timeline

    def play_timeline(self, timeline: Timeline) -> None:
        """Inicia la reproducción de una Timeline ya construida."""
        if timeline.sample_rate != self._sample_rate:
            raise ValueError(
                f"La Timeline tiene sample_rate={timeline.sample_rate}, "
                f"pero el motor opera a {self._sample_rate} Hz."
            )

        self._stop_stream_only()

        with self._lock:
            self._timeline = timeline
            self._sample_index = 0
            self._event_cursor = 0
            self._active_voices.clear()
            self._state = PlaybackState.PLAYING

        self._open_and_start_stream()

    def pause(self) -> None:
        """Pausa la reproducción conservando la posición exacta en muestras."""
        with self._lock:
            if self._state != PlaybackState.PLAYING:
                return
            self._state = PlaybackState.PAUSED
            self._active_voices.clear()

        self._stop_stream_only()

    def resume(self) -> None:
        """Reanuda la reproducción exactamente en la muestra donde se pausó."""
        with self._lock:
            if self._state != PlaybackState.PAUSED or self._timeline is None:
                return
            if self._sample_index >= self._timeline.total_samples:
                self._state = PlaybackState.STOPPED
                return
            self._state = PlaybackState.PLAYING

        self._open_and_start_stream()

    def toggle_play_pause(
        self,
        song: Song | None = None,
        *,
        start_block_index: int = 0,
        count_in_measures: int = 0,
    ) -> None:
        """Alterna entre Play y Pausa (pensado para el atajo de teclado Espacio)."""
        with self._lock:
            state = self._state

        if state == PlaybackState.PLAYING:
            self.pause()
        elif state == PlaybackState.PAUSED:
            self.resume()
        elif song is not None:
            self.play(
                song,
                start_block_index=start_block_index,
                count_in_measures=count_in_measures,
            )

    def stop(self) -> None:
        """Detiene la reproducción y reinicia el cursor al inicio."""
        with self._lock:
            self._state = PlaybackState.STOPPED
            self._sample_index = 0
            self._event_cursor = 0
            self._active_voices.clear()

        self._stop_stream_only()

    def close(self) -> None:
        """Libera el dispositivo de audio al cerrar la aplicación."""
        self.stop()

    def __enter__(self) -> MetronomeEngine:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def snapshot(self) -> PlaybackSnapshot:
        """Devuelve una instantánea consistente del estado actual para la UI."""
        with self._lock:
            state = self._state
            timeline = self._timeline
            sample_index = self._sample_index
            timbre = self._timbre
            volume = self._volume

        if timeline is None:
            return PlaybackSnapshot(
                state=state,
                sample_index=0,
                total_samples=0,
                elapsed_seconds=0.0,
                total_duration_seconds=0.0,
                current_event=None,
                timbre=timbre,
                volume=volume,
            )

        clamped_sample = min(sample_index, timeline.total_samples)
        current_event = (
            timeline.event_at_or_before(max(0, clamped_sample - 1))
            if state != PlaybackState.STOPPED
            else None
        )
        return PlaybackSnapshot(
            state=state,
            sample_index=clamped_sample,
            total_samples=timeline.total_samples,
            elapsed_seconds=clamped_sample / float(timeline.sample_rate),
            total_duration_seconds=timeline.total_duration_seconds,
            current_event=current_event,
            timbre=timbre,
            volume=volume,
        )

    def render_frames(self, frames: int) -> tuple[np.ndarray, bool]:
        """Genera el siguiente bloque mono `float32` avanzando el reloj en muestras.

        Retorna `(buffer, finished)`. Se ejecuta desde el callback de `sounddevice`
        y también puede invocarse directamente en pruebas unitarias sin hardware.
        """
        mix = np.zeros(frames, dtype=np.float32)

        with self._lock:
            if self._state != PlaybackState.PLAYING or self._timeline is None:
                return mix, True

            timeline = self._timeline
            bank = self._current_bank
            volume = self._volume
            window_start = self._sample_index
            window_end = window_start + frames

            # 1. Continuar voces que comenzaron en un bloque anterior.
            remaining_voices: list[_ActiveVoice] = []
            for voice in self._active_voices:
                available = voice.waveform.size - voice.offset
                to_copy = min(frames, available)
                if to_copy > 0:
                    mix[:to_copy] += voice.waveform[voice.offset : voice.offset + to_copy]
                new_offset = voice.offset + to_copy
                if new_offset < voice.waveform.size:
                    remaining_voices.append(
                        _ActiveVoice(waveform=voice.waveform, offset=new_offset)
                    )

            # 2. Disparar todos los eventos de la línea de tiempo dentro de [window_start, window_end).
            events = timeline.events
            total_events = len(events)
            cursor = self._event_cursor

            while cursor < total_events and events[cursor].sample_index < window_end:
                event = events[cursor]
                cursor += 1

                if event.sample_index < window_start:
                    # Evento anterior al cursor actual (p. ej. si se reanudó tras un salto).
                    continue

                local_start = event.sample_index - window_start
                wave = bank.get_sample(event.accent, is_count_in=event.is_count_in)
                space = frames - local_start
                to_copy = min(space, wave.size)
                if to_copy > 0:
                    mix[local_start : local_start + to_copy] += wave[:to_copy]
                if to_copy < wave.size:
                    remaining_voices.append(
                        _ActiveVoice(waveform=wave, offset=to_copy)
                    )

            self._event_cursor = cursor
            self._active_voices = remaining_voices
            self._sample_index = window_end

            finished = (
                self._sample_index >= timeline.total_samples
                and len(self._active_voices) == 0
            )
            if finished:
                self._state = PlaybackState.STOPPED
                self._sample_index = timeline.total_samples

        if volume != 1.0:
            mix *= np.float32(volume)
        np.clip(mix, -1.0, 1.0, out=mix)
        return mix, finished

    def _audio_callback(
        self,
        outdata: np.ndarray,
        frames: int,
        _time_info: Any,
        _status: Any,
    ) -> None:
        mix, finished = self.render_frames(frames)
        outdata[:, 0] = mix
        if finished:
            raise sd.CallbackStop()

    def _open_and_start_stream(self) -> None:
        stream = self._stream_factory(
            samplerate=self._sample_rate,
            blocksize=self._blocksize,
            channels=1,
            dtype="float32",
            callback=self._audio_callback,
        )
        with self._lock:
            self._stream = stream
        try:
            stream.start()
        except Exception:
            self._stop_stream_only()
            with self._lock:
                self._state = PlaybackState.STOPPED
            raise

    def _stop_stream_only(self) -> None:
        """Detiene y cierra el OutputStream fuera del lock para evitar deadlocks."""
        with self._lock:
            stream = self._stream
            self._stream = None

        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()


def _run_console_demo() -> int:
    """Prueba auditiva rápida por consola para validar los timbres y cambios de compás."""
    import argparse

    from src.core.models import IntervalBlock
    from src.core.music import CompoundBpmUnit, SubdivisionId, TimeSignature

    parser = argparse.ArgumentParser(
        description="Prueba auditiva en vivo del motor de audio de Clong."
    )
    parser.add_argument(
        "--timbre",
        choices=["wood", "mechanical", "digital", "all"],
        default="wood",
        help="Timbre a reproducir (wood, mechanical, digital o all).",
    )
    parser.add_argument(
        "--volume",
        type=float,
        default=0.8,
        help="Volumen maestro entre 0.0 y 1.0 (por defecto 0.8).",
    )
    parser.add_argument(
        "--count-in",
        type=int,
        default=1,
        help="Compases de count-in previos (por defecto 1).",
    )
    args = parser.parse_args()

    demo_song = Song(
        name="Demo Clong",
        blocks=[
            IntervalBlock(
                label="Intro 4/4",
                measures=2,
                time_signature=TimeSignature(4, 4),
                bpm=110.0,
                subdivision=SubdivisionId.BEAT.value,
            ),
            IntervalBlock(
                label="Vals 3/4 (Corcheas)",
                measures=2,
                time_signature=TimeSignature(3, 4),
                bpm=132.0,
                subdivision=SubdivisionId.EIGHTH.value,
            ),
            IntervalBlock(
                label="Barcarola 6/8",
                measures=2,
                time_signature=TimeSignature(6, 8),
                bpm=72.0,
                subdivision=SubdivisionId.EIGHTH.value,
                compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
            ),
        ],
    )

    timbres = list(Timbre) if args.timbre == "all" else [Timbre(args.timbre)]

    with MetronomeEngine(volume=args.volume) as engine:
        for timbre in timbres:
            engine.set_timbre(timbre)
            print(f"\n▶ Reproduciendo demo con timbre: {timbre.display_name} ({timbre.value})")
            engine.play(demo_song, count_in_measures=args.count_in)

            last_key: tuple[int, int, int, bool] | None = None
            try:
                while True:
                    snap = engine.snapshot()
                    ev = snap.current_event
                    if ev is not None:
                        key = (ev.block_index, ev.measure_number, ev.beat_number, ev.is_count_in)
                        if key != last_key:
                            phase = "COUNT-IN" if ev.is_count_in else f"Comp. {ev.measure_number}"
                            print(
                                f"  [{ev.block_label}] {phase} | "
                                f"Pulso {ev.beat_number}/{ev.beats_per_measure} | "
                                f"{ev.time_signature} @ {ev.bpm:g} BPM"
                            )
                            last_key = key
                    if snap.state == PlaybackState.STOPPED:
                        break
                    time.sleep(0.015)
            except KeyboardInterrupt:
                engine.stop()
                print("\n⏹ Detenido por el usuario.")
                return 0

    print("\n✔ Demo finalizada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(_run_console_demo())
