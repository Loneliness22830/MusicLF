"""A lightweight visual meter of the audio decoded by the playing Qt deck.
No microphone, file copy, secondary playback, network request or audio storage.
"""
import math
from functools import lru_cache
import time

from PySide6.QtCore import QObject, Slot
from PySide6.QtMultimedia import QAudioBuffer, QAudioFormat
try:
    from PySide6.QtMultimedia import QAudioBufferOutput
except ImportError:  # Qt before 6.8: preserve the normal static header and audio playback
    QAudioBufferOutput = None

import numpy as np

_ZERO = (0.0, 0.0, 0.0, 0.0)
BANDS = 24
_SILENT = _ZERO + (0.0,) * BANDS
_EDGES = np.geomspace(45., 16000., BANDS + 1)
_EDGES[0] = 0.
_FORMATS = {
    QAudioFormat.SampleFormat.UInt8: (np.uint8, 128.0, 128.0),
    QAudioFormat.SampleFormat.Int16: (np.int16, 32768.0, 0.0),
    QAudioFormat.SampleFormat.Int32: (np.int32, 2147483648.0, 0.0),
    QAudioFormat.SampleFormat.Float: (np.float32, 1.0, 0.0),
}


@lru_cache(maxsize=16)
def _bins(length, rate):
    hz = np.fft.rfftfreq(length, 1 / rate)
    indices = np.minimum(BANDS - 1, np.maximum(0, np.searchsorted(_EDGES, hz, side="right") - 1))
    # Slices replace three per-buffer boolean mask allocations. FFT bins
    # are monotonically ordered; the original half-open frequency ranges
    # remain identical, including the Nyquist bin.
    cuts = tuple(int(np.searchsorted(hz, x, side="left")) for x in (250, 2200))
    return np.hanning(length), indices, cuts


def audio_features(buffer):
    """RMS and energy in bass, mids, highs. Bounded samples; stereo is not mixed
    together, so opposite phases (including 8D audio) cannot cancel the meter.
    """
    if not buffer.isValid() or not buffer.frameCount():
        return _SILENT
    fmt = buffer.format()
    spec = _FORMATS.get(fmt.sampleFormat())
    channels, rate = fmt.channelCount(), fmt.sampleRate()
    if not spec or not 1 <= channels <= 16 or rate <= 0:
        return _SILENT
    dtype, scale, off = spec
    raw = np.frombuffer(buffer.constData(), dtype=dtype)
    n = raw.size // channels
    if n <= 0:
        return _SILENT
    # Most audio frames contain 1024–2048 samples. Bound extremely large buffers.
    sig = raw[:n * channels].reshape(n, channels)
    if n > 4096:
        sig = sig[-4096:]
    # Deinterleave once, with samples contiguous for per-channel FFT.
    # Integer PCM is finite and already in range, so no cleanup or clipping.
    sig = np.array(sig.T, dtype=np.float32, order="C", copy=True)
    if off:
        sig -= off
    if scale != 1.0:
        sig *= 1.0 / scale
    if dtype is np.float32:
        np.clip(sig, -1, 1, out=sig)
        np.nan_to_num(sig, copy=False, nan=0., posinf=0., neginf=0.)
    rms = float(np.sqrt(np.mean(sig * sig)))
    if rms < 0.00005:
        return _SILENT
    amp = min(1.0, math.pow(rms, .6) * 1.65)
    length = sig.shape[1]
    if length < 32:
        return (amp, 0., 0., 0.) + (0.,) * BANDS
    # At most 2048 samples per FFT; choose a consecutive interval to avoid aliasing.
    sig = sig[:, -2048:]
    length = sig.shape[1]
    window, indices, cuts = _bins(length, rate)
    centered = (sig - sig.mean(axis=1, keepdims=True)) * window
    power = (np.abs(np.fft.rfft(centered, axis=-1)) ** 2).mean(axis=0)
    power[0] = 0
    total = float(power.sum())
    if total <= 1e-12:
        return (amp, 0., 0., 0.) + (0.,) * BANDS

    def band(lo, hi):
        part = float(power[lo:hi].sum()) / total
        return min(1., amp * math.sqrt(max(0., part)) * 1.2)

    # Log-spaced frequency bars; one FFT powers both the headline and planet.
    energy = np.bincount(indices, weights=power, minlength=BANDS) / total
    bars = np.minimum(1., amp * np.sqrt(np.maximum(energy, 0.)) * 2.4)
    return (amp, band(0, cuts[0]), band(cuts[0], cuts[1]), band(cuts[1], len(power))) + tuple(map(float, bars))


def audio_levels(buffer):
    return audio_features(buffer)[:4]


class WaveMeter(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        if QAudioBufferOutput is None:
            raise ImportError("Audio buffer output unavailable")
        self.output = QAudioBufferOutput(self)
        self.output.audioBufferReceived.connect(self._receive)
        self.enabled = False
        self.reset()

    def reset(self):
        self.last = _SILENT
        self.at = 0.
        self.count = 0

    def set_enabled(self, on):
        self.enabled = bool(on)
        self.reset()

    @Slot(QAudioBuffer)
    def _receive(self, buffer):
        if not self.enabled:
            return
        now = time.monotonic()
        # Decoders can deliver many tiny frames. Visuals need at most 30 samples/s.
        if self.at and now - self.at < 1 / 30:
            return
        try:
            self.last = audio_features(buffer)
            self.at = now
            self.count += 1
        except (TypeError, ValueError, BufferError, OverflowError):
            # Bad / unfamiliar decoder buffer: idle visual, never disrupt playback.
            self.reset()

    def levels(self):
        if not self.enabled or time.monotonic() - self.at > .35:
            return list(_ZERO)
        return list(self.last[:4])

    def spectrum(self):
        if not self.enabled or time.monotonic() - self.at > .35:
            return [0.] * BANDS
        return list(self.last[4:])
