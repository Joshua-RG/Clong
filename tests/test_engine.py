"""Pruebas unitarias para el motor de reproducción en tiempo real (sin hardware)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
import sounddevice as sd

from src.audio.engine import MetronomeEngine, PlaybackState
from src.core.models import IntervalBlock, Song, Timbre
from src.core.music import TimeSignature
from src.core.timeline import DEFAULT_SAMPLE_RATE


class FakeOutputStream:
    """Stream simulado para probar el ciclo de vida del motor sin dispositivo físico."""

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.callback = kwargs["callback"]
        self.started = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


def _sample_song() -> Song:
    return Song(
        name="Test Engine",
        blocks=[
            IntervalBlock(
                label="A",
                measures=1,
                time_signature=TimeSignature(4, 4),
                bpm=120.0,
            ),  # 2.0 s = 88,200 muestras, eventos en 0, 22050, 44100, 66150
            IntervalBlock(
                label="B",
                measures=1,
                time_signature=TimeSignature(2, 4),
                bpm=120.0,
            ),  # 1.0 s = 44,100 muestras, eventos en 88200, 110250
        ],
    )


class TestMetronomeEngineRendering:
    def test_render_places_clicks_at_exact_timeline_samples_across_buffer_boundaries(
        self,
    ) -> None:
        streams: list[FakeOutputStream] = []

        def factory(**kwargs: Any) -> FakeOutputStream:
            s = FakeOutputStream(**kwargs)
            streams.append(s)
            return s

        engine = MetronomeEngine(
            sample_rate=DEFAULT_SAMPLE_RATE,
            blocksize=512,
            timbre=Timbre.DIGITAL,
            volume=1.0,
            stream_factory=factory,
        )
        song = _sample_song()
        tl = engine.play(song)
        assert len(streams) == 1 and streams[0].started is True

        # Renderizar toda la pieza usando un blocksize no alineado (512 muestras)
        # para garantizar que los clics cruzan límites de buffer sin cortes ni drift.
        chunks: list[np.ndarray] = []
        finished = False
        while not finished:
            buf, finished = engine.render_frames(512)
            chunks.append(buf)

        rendered = np.concatenate(chunks)
        assert engine.snapshot().state == PlaybackState.STOPPED
        assert np.max(np.abs(rendered)) <= 1.0

        # Verificar que justo antes de cada evento (en silencios) hay ~0 y justo después
        # de event.sample_index aparece energía del clic.
        for ev in tl.events:
            idx = ev.sample_index
            if idx >= 500:
                assert float(np.max(np.abs(rendered[idx - 200 : idx]))) < 1e-4
            click_window = rendered[idx : idx + 600]
            assert float(np.max(np.abs(click_window))) > 0.2

    def test_audio_callback_raises_callback_stop_on_completion(self) -> None:
        created: list[FakeOutputStream] = []
        engine = MetronomeEngine(
            blocksize=1024,
            stream_factory=lambda **kw: created.append(FakeOutputStream(**kw)) or created[-1],
        )
        song = Song(
            name="Short",
            blocks=[IntervalBlock(measures=1, time_signature=TimeSignature(2, 4), bpm=240.0)],
        )  # 0.5 s = 22,050 muestras
        engine.play(song)

        out = np.zeros((1024, 1), dtype=np.float32)
        stopped_by_exception = False
        for _ in range(100):
            try:
                created[0].callback(out, 1024, None, None)
            except sd.CallbackStop:
                stopped_by_exception = True
                break

        assert stopped_by_exception is True
        assert engine.snapshot().state == PlaybackState.STOPPED


class TestMetronomeEngineControls:
    def test_pause_resume_stop_and_snapshot(self) -> None:
        streams: list[FakeOutputStream] = []
        engine = MetronomeEngine(
            blocksize=512,
            stream_factory=lambda **kw: streams.append(FakeOutputStream(**kw)) or streams[-1],
        )
        song = _sample_song()
        engine.play(song, count_in_measures=1)

        # Avanzar 45 bloques (~23,040 muestras => ya pasó el pulso 2 del count-in en 22,050).
        for _ in range(45):
            engine.render_frames(512)

        snap_playing = engine.snapshot()
        assert snap_playing.state == PlaybackState.PLAYING
        assert snap_playing.sample_index == 45 * 512
        assert snap_playing.current_event is not None
        assert snap_playing.current_event.is_count_in is True
        assert snap_playing.current_event.beat_number == 2

        # Pausar conserva exactamente la muestra y cierra el stream activo.
        engine.pause()
        assert streams[0].stopped is True and streams[0].closed is True
        snap_paused = engine.snapshot()
        assert snap_paused.state == PlaybackState.PAUSED
        assert snap_paused.sample_index == 45 * 512

        # Reanudar abre un nuevo stream desde la misma muestra exacta.
        engine.resume()
        assert len(streams) == 2 and streams[1].started is True
        assert engine.snapshot().state == PlaybackState.PLAYING
        assert engine.snapshot().sample_index == 45 * 512

        # Toggle pausa y luego Stop reinicia a 0.
        engine.toggle_play_pause()
        assert engine.snapshot().state == PlaybackState.PAUSED

        engine.stop()
        snap_stopped = engine.snapshot()
        assert snap_stopped.state == PlaybackState.STOPPED
        assert snap_stopped.sample_index == 0
        assert snap_stopped.current_event is None

    def test_live_timbre_and_volume_change_during_playback(self) -> None:
        engine = MetronomeEngine(
            timbre=Timbre.WOOD,
            volume=1.0,
            stream_factory=lambda **kw: FakeOutputStream(**kw),
        )
        song = Song(
            name="Live",
            blocks=[IntervalBlock(measures=1, time_signature=TimeSignature(4, 4), bpm=120.0)],
        )
        engine.play(song)
        first_chunk, _ = engine.render_frames(512)
        assert float(np.max(np.abs(first_chunk))) > 0.3

        # Bajar volumen a 0.0 y cambiar timbre a Mecánico en vivo sin detener.
        engine.set_timbre(Timbre.MECHANICAL)
        engine.set_volume(0.0)
        snap = engine.snapshot()
        assert snap.state == PlaybackState.PLAYING
        assert snap.timbre == Timbre.MECHANICAL
        assert snap.volume == 0.0

        muted_chunk, _ = engine.render_frames(512)
        assert float(np.max(np.abs(muted_chunk))) == 0.0

    def test_invalid_volume_raises(self) -> None:
        engine = MetronomeEngine(stream_factory=lambda **kw: FakeOutputStream(**kw))
        with pytest.raises(ValueError):
            engine.set_volume(-0.1)
        with pytest.raises(ValueError):
            engine.set_volume(1.2)
