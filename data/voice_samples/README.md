# Voice Samples — Setup Guide

This folder holds your voice recordings used to clone your voice with the XTTS-v2 model.

## What You Need

| Requirement | Details |
|---|---|
| Duration | 10–15 minutes total (more = better quality) |
| Format | `.wav` (16-bit PCM, 22050 Hz or higher) |
| Language | English (speak clearly and naturally) |
| Noise | Record in a quiet room with minimal echo |

## Recording Instructions

1. Use **Audacity** (free) or your phone voice recorder
2. Speak naturally — read a book, describe your day, etc.
3. Export/convert to `.wav` format
4. Place all files in this folder

## Special File — reference.wav

The voice cloning engine specifically picks up **`reference.wav`** as your primary voice reference. This should be a clean, 10–30 second clip of you speaking in a natural tone.

```
data/voice_samples/
├── reference.wav     ← Required: main reference clip (10-30 sec)
├── sample_01.wav     ← Additional training audio
├── sample_02.wav
└── ...
```

## Conversion (if needed)

If your audio is in `.mp3` or another format, convert with ffmpeg:

```bash
ffmpeg -i your_file.mp3 -ar 22050 -ac 1 reference.wav
```
