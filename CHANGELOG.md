# Changelog

All notable changes to STT Server are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project uses [Semantic Versioning](https://semver.org/).

## 1.0.0 - 2026-12-06

First public release.

### Added

- `POST /api/transcribe`: any audio format ffmpeg can read (WAV/MP3/OGG/WebM/M4A),
  converted to 16 kHz mono and transcribed with whisper.cpp.
- `GET /api/info`: whisper binary, model name and ffmpeg status.
- Web page "Catatan Suara": record from the phone mic or upload a file.
- ffmpeg auto-discovery (PATH or the winget install folder).
- CORS headers so other local dashboards can call the API.
- Self test (`Test-SttServer.ps1`) and GitHub Actions CI.
