"""MOD-401: local duration checks before ASR; no audio retained."""
import io
import wave


def validate_audio(data):
    if data.startswith(b"RIFF") and data[8:12] == b"WAVE":
        try:
            with wave.open(io.BytesIO(data), "rb") as source:
                seconds = source.getnframes() / source.getframerate()
                if not 0 < seconds <= 60:
                    raise ValueError()
            return "audio/wav", "voice.wav"
        except (wave.Error, ZeroDivisionError, EOFError):
            raise ValueError("AUDIO_INVALID") from None
    # MPEG Layer III: sum verified complete frame durations, not client metadata.
    cursor = 0
    if data.startswith(b"ID3") and len(data) >= 10:
        if any(value & 128 for value in data[6:10]):
            raise ValueError("AUDIO_INVALID")
        cursor = 10 + sum(value << shift for value, shift in zip(data[6:10], (21, 14, 7, 0)))
    duration, frames = 0.0, 0
    while cursor + 4 <= len(data):
        if data[cursor:cursor + 3] == b"TAG" and len(data) - cursor == 128:
            cursor = len(data)
            break
        header = int.from_bytes(data[cursor:cursor + 4], "big")
        version, layer, rate_index, sample_index = (header >> 19) & 3, (header >> 17) & 3, (header >> 12) & 15, (header >> 10) & 3
        if header >> 21 != 2047 or version == 1 or layer != 1 or rate_index in (0, 15) or sample_index == 3:
            raise ValueError("AUDIO_INVALID")
        rates = [32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320] if version == 3 else [8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]
        sample_rate = [44100, 48000, 32000][sample_index] // (1 if version == 3 else 2 if version == 2 else 4)
        frame_length = (144 if version == 3 else 72) * rates[rate_index - 1] * 1000 // sample_rate + ((header >> 9) & 1)
        if cursor + frame_length > len(data):
            raise ValueError("AUDIO_INVALID")
        duration += (1152 if version == 3 else 576) / sample_rate
        if duration > 60:
            raise ValueError("AUDIO_DURATION")
        cursor += frame_length
        frames += 1
    if not frames or cursor != len(data):
        raise ValueError("AUDIO_FORMAT_UNSUPPORTED")
    return "audio/mpeg", "voice.mp3"
