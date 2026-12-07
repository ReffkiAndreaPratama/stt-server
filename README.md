# STT Server (Suara → Teks)

Layanan pengenal suara lokal yang bisa dipakai semua project rumah: terima audio
dari HP/ESP32/script apa pun, balas dengan teks. Plus halaman "Catatan Suara"
(rekam dari mikrofon HP atau unggah file, lihat hasilnya).

```
HP/ESP32/script ──audio──► stt_server.py ──ffmpeg──► 16k mono WAV ──► whisper.cpp ──► teks
```

## Jalankan

Butuh: **ffmpeg**, **whisper.cpp** (`whisper-cli`) + model ggml (lihat README `subtitle-gen`).

```powershell
$env:WHISPER_BIN = "D:\...\whisper-cli.exe"
$env:WHISPER_MODEL = "D:\...\ggml-base.bin"
python stt_server.py
```

Buka `http://IP-PC:8754/` dari HP.

Variabel lain: `FFMPEG` (path ffmpeg), `PORT` (default 8754), `LANG_CODE` (default `id`).

## API

| Endpoint | Method | Body | Hasil |
| --- | --- | --- | --- |
| `/api/transcribe` | POST | audio biner (WAV/MP3/OGG/WebM/M4A) | `{"ok":true,"text":"…","lang":"id"}` |
| `/api/info` | GET | - | status whisper/ffmpeg/model |

Contoh dari PowerShell:

```powershell
Invoke-RestMethod http://192.168.1.36:8754/api/transcribe -Method Post -InFile rekaman.wav -ContentType audio/wav
```

## Sudah diuji

Dengan whisper.cpp + model `ggml-base` terpasang di mesin pengembangan:

- WAV suara sintetis Indonesia ditranskripsi: "Inikin Takadaban Suara Yang Dikareem Dari Telepon K-computer"
- OGG (dikonversi server lewat ffmpeg) juga ditranskripsi - jalur konversi bekerja.

Kualitas teks masih kasar - **model base kurang akurat untuk Bahasa Indonesia**;
gunakan model `small` atau lebih besar untuk hasil layak pakai.

## Batasan

- Satu request diproses per waktu di tiap runspace? Server memakai threading, tapi whisper
  sendiri berjalan satu per satu per file - audio panjang bisa lama.
- Maks 100 MB per unggahan.
- UI rekam dari mikrofon belum diuji langsung (butuh suara manusia).
