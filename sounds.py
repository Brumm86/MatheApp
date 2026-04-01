"""
Plattformübergreifende Soundeffekte ohne externe Bibliotheken.

Strategie (Priorität):
  1. winsound  – Windows (eingebaut)
  2. wave + ossaudiodev – Linux  (selten verfügbar)
  3. subprocess afplay  – macOS
  4. subprocess paplay/aplay – Linux mit PulseAudio/ALSA
  5. Still silent        – kein Fehler, einfach kein Ton

Alle Töne werden als rohe PCM-WAV-Daten on-the-fly erzeugt,
keine .wav-Datei auf der Festplatte notwendig.
"""

import io
import math
import platform
import struct
import subprocess
import threading
import wave

# ── PCM-Synthese ─────────────────────────────────────────────────────────────

SAMPLE_RATE = 22050   # Hz
VOLUME      = 0.45    # 0..1


def _sine_wave(freq: float, duration: float,
               fade_ms: int = 20, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Erzeugt einen reinen Sinuston als 16-bit mono PCM."""
    n_samples = int(sample_rate * duration)
    fade_n    = int(sample_rate * fade_ms / 1000)
    data = []
    for i in range(n_samples):
        t   = i / sample_rate
        val = math.sin(2 * math.pi * freq * t) * VOLUME
        # fade-in / fade-out
        if i < fade_n:
            val *= i / fade_n
        elif i > n_samples - fade_n:
            val *= (n_samples - i) / fade_n
        data.append(int(val * 32767))
    return struct.pack(f"<{n_samples}h", *data)


def _chord(freqs: list[float], duration: float) -> bytes:
    """Überlagert mehrere Sinustöne."""
    n_samples = int(SAMPLE_RATE * duration)
    fade_n    = int(SAMPLE_RATE * 0.02)
    data = []
    for i in range(n_samples):
        t   = i / SAMPLE_RATE
        val = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs) * VOLUME
        if i < fade_n:
            val *= i / fade_n
        elif i > n_samples - fade_n:
            val *= (n_samples - i) / fade_n
        data.append(max(-32768, min(32767, int(val * 32767))))
    return struct.pack(f"<{n_samples}h", *data)


def _pcm_to_wav(pcm: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Verpackt rohe PCM-Daten in einen WAV-Puffer."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()


# ── Vorberechnete Sounds ──────────────────────────────────────────────────────

def _build_sounds() -> dict[str, bytes]:
    """Erzeugt alle WAV-Puffer beim Import (einmalig)."""
    sounds = {}

    # ✅ Richtig – kurze aufsteigende Terz
    pcm = _sine_wave(523.25, 0.08) + _sine_wave(659.25, 0.12)
    sounds["correct"] = _pcm_to_wav(pcm)

    # ❌ Falsch – abfallende Quinte
    pcm = _sine_wave(392.0, 0.07) + _sine_wave(261.63, 0.14)
    sounds["wrong"] = _pcm_to_wav(pcm)

    # 🎉 Level-Up – Arpeggio C-E-G-C'
    pcm = (
        _sine_wave(261.63, 0.10) +
        _sine_wave(329.63, 0.10) +
        _sine_wave(392.00, 0.10) +
        _sine_wave(523.25, 0.22)
    )
    sounds["levelup"] = _pcm_to_wav(pcm)

    # 🏆 Abzeichen – glänzender Chord
    pcm = _chord([523.25, 659.25, 783.99], 0.45)
    sounds["badge"] = _pcm_to_wav(pcm)

    # ⭐⭐⭐ Perfektes Blatt – Fanfare
    pcm = (
        _sine_wave(523.25, 0.08) +
        _sine_wave(659.25, 0.08) +
        _sine_wave(783.99, 0.08) +
        _chord([523.25, 659.25, 783.99, 1046.50], 0.40)
    )
    sounds["perfect"] = _pcm_to_wav(pcm)

    # 🔘 Button-Click – kurzer Tick
    pcm = _sine_wave(880.0, 0.04)
    sounds["click"] = _pcm_to_wav(pcm)

    return sounds


_SOUNDS: dict[str, bytes] = _build_sounds()
_SYSTEM = platform.system()


# ── Wiedergabe ───────────────────────────────────────────────────────────────

def _play_wav_bytes(wav: bytes) -> None:
    """Spielt WAV-Bytes synchron ab (wird im Thread aufgerufen)."""
    if _SYSTEM == "Windows":
        try:
            import winsound
            winsound.PlaySound(wav, winsound.SND_MEMORY)
            return
        except Exception:
            pass

    # macOS / Linux: temporäre Pipe über subprocess
    if _SYSTEM == "Darwin":
        try:
            proc = subprocess.Popen(
                ["afplay", "-"],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            proc.stdin.write(wav)
            proc.stdin.close()
            proc.wait()
            return
        except Exception:
            pass

    # Linux: paplay (PulseAudio) oder aplay (ALSA)
    for cmd in (["paplay", "--raw", "--rate=22050",
                  "--format=s16le", "--channels=1"],
                ["aplay", "-q", "-f", "S16_LE", "-r", "22050", "-c", "1"]):
        try:
            # aplay braucht PCM, kein WAV-Header → WAV ist aber auch ok mit aplay
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            proc.stdin.write(wav)
            proc.stdin.close()
            proc.wait()
            return
        except FileNotFoundError:
            continue
        except Exception:
            break  # Pipe-Fehler – trotzdem weitermachen


def play(name: str) -> None:
    """Spielt einen benannten Sound asynchron ab (blockiert nicht die GUI)."""
    wav = _SOUNDS.get(name)
    if wav is None:
        return
    threading.Thread(target=_play_wav_bytes, args=(wav,), daemon=True).start()