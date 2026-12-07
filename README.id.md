# STT Server (Speech to Text)

Local speech recognition service for every home project: send audio from a
phone, an ESP32 or any script, get text back. Includes a "Voice Notes" page
(record from the phone microphone or upload a file and see the result).

```
phone/ESP32/script --audio--> stt_server.py --ffmpeg--> 16 kHz mono WAV --whisper.cpp--> text
```

## Run

Requires: **ffmpeg**, **whisper.cpp** (`whisper-cli`) + a ggml model (see the
`subtitle-gen` README).

```powershell
$env:WHISPER_BIN = "D:\...\whisper-cli.exe"
$env:WHISPER_MODEL = "D:\...\ggml-base.bin"
python stt_server.py
```

Open `http://PC-IP:8754/` from your phone.

Other variables: `FFMPEG` (ffmpeg path), `PORT` (default 8754), `LANG_CODE` (default `id`).

## API

| Endpoint | Method | Body | Result |
| --- | --- | --- | --- |
| `/api/transcribe` | POST | binary audio (WAV/MP3/OGG/WebM/M4A) | `{"ok":true,"text":"...","lang":"id"}` |
| `/api/info` | GET | - | whisper/ffmpeg/model status |

Example:

```powershell
Invoke-RestMethod http://192.168.1.36:8754/api/transcribe -Method Post -InFile rekaman.wav -ContentType audio/wav
```

## Test

```powershell
.\Test-SttServer.ps1
```

The self test starts the server on a free port and checks the static page, the
API and the error handling - no whisper model needed.

## License

[MIT](LICENSE) © Reffki Andrea Pratama
