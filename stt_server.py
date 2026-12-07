#!/usr/bin/env python3
"""
STT Server lokal - pengenal suara (speech-to-text) untuk semua project rumah.

Menerima audio apa pun (WAV/MP3/OGG/WebM) lewat HTTP, mengubahnya dengan ffmpeg
ke 16 kHz mono, lalu mentranskripsi dengan whisper.cpp.

Butuh: ffmpeg, whisper.cpp (whisper-cli) + model ggml.
Atur lewat env:
  WHISPER_BIN    path whisper-cli.exe
  WHISPER_MODEL  path model ggml (mis. ggml-base.bin)
  FFMPEG         path ffmpeg.exe (default: cari di PATH)
  PORT           default 8754
  LANG           default id

API:
  POST /api/transcribe   body = audio biner (Content-Type apa pun)
  GET  /api/info         status server & model

Jalankan:  python stt_server.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(HERE, 'public')
PORT = int(os.environ.get('PORT', '8754'))
LANG = os.environ.get('LANG_CODE', 'id')

WHISPER_BIN = os.environ.get('WHISPER_BIN', '')
WHISPER_MODEL = os.environ.get('WHISPER_MODEL', '')
FFMPEG = os.environ.get('FFMPEG', '')

MIME = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
        '.js': 'application/javascript; charset=utf-8', '.svg': 'image/svg+xml'}

MAX_UPLOAD = 100 * 1024 * 1024  # 100 MB


def find_ffmpeg():
    if FFMPEG and os.path.isfile(FFMPEG):
        return FFMPEG
    found = shutil.which('ffmpeg')
    if found:
        return found
    # winget sering tidak masuk PATH sesi lama
    local = os.environ.get('LOCALAPPDATA', '')
    if local:
        base = os.path.join(local, 'Microsoft', 'WinGet')
        for root, _dirs, files in os.walk(base):
            if 'ffmpeg.exe' in files:
                return os.path.join(root, 'ffmpeg.exe')
    return ''


def transcribe_audio(data, suffix='.bin'):
    """Simpan audio, konversi ke WAV 16k mono, transkripsi. Kembalikan teks."""
    if not WHISPER_BIN or not os.path.isfile(WHISPER_BIN):
        raise RuntimeError('whisper-cli tidak ditemukan (atur WHISPER_BIN)')
    if not WHISPER_MODEL or not os.path.isfile(WHISPER_MODEL):
        raise RuntimeError('model whisper tidak ditemukan (atur WHISPER_MODEL)')
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError('ffmpeg tidak ditemukan')

    workdir = tempfile.mkdtemp(prefix='stt_')
    raw = os.path.join(workdir, 'input' + suffix)
    wav = os.path.join(workdir, 'audio.wav')
    prefix = os.path.join(workdir, 'hasil')
    try:
        with open(raw, 'wb') as fh:
            fh.write(data)

        convert = [ffmpeg, '-y', '-i', raw, '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', wav]
        proc = subprocess.run(convert, capture_output=True, timeout=120)
        if proc.returncode != 0 or not os.path.isfile(wav):
            raise RuntimeError('Audio tidak bisa dibaca: ' + proc.stderr.decode('utf-8', 'replace')[-200:])

        cmd = [WHISPER_BIN, '-m', WHISPER_MODEL, '-f', wav, '-l', LANG, '-otxt', '-of', prefix, '-nt']
        subprocess.run(cmd, check=True, capture_output=True, timeout=600)

        txt = prefix + '.txt'
        if not os.path.isfile(txt):
            return ''
        with open(txt, 'r', encoding='utf-8', errors='replace') as fh:
            return fh.read().strip()
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


class Handler(BaseHTTPRequestHandler):
    server_version = 'STTServer/1.0'

    def log_message(self, fmt, *args):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % args))

    def _send(self, code, body=b'', ctype='application/json; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        self._send(204)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/api/info':
            self._json({
                'ok': True,
                'whisper': WHISPER_BIN if os.path.isfile(WHISPER_BIN or '-') else '',
                'model': os.path.basename(WHISPER_MODEL or ''),
                'ffmpeg': find_ffmpeg(),
                'lang': LANG,
            })
            return
        if path == '/':
            path = '/index.html'
        rel = path.lstrip('/')
        full = os.path.abspath(os.path.join(WEB_DIR, rel))
        if os.path.commonpath([full, WEB_DIR]) != WEB_DIR or not os.path.isfile(full):
            self._send(404, b'Not found', 'text/plain; charset=utf-8')
            return
        ext = os.path.splitext(full)[1].lower()
        with open(full, 'rb') as fh:
            body = fh.read()
        self._send(200, body, MIME.get(ext, 'application/octet-stream'))

    def do_POST(self):
        path = urlparse(self.path).path
        if path != '/api/transcribe':
            self._json({'ok': False, 'message': 'Tidak ada'}, 404)
            return
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = 0
        if length <= 0:
            self._json({'ok': False, 'message': 'Body kosong'}, 400)
            return
        if length > MAX_UPLOAD:
            self._json({'ok': False, 'message': 'Audio terlalu besar (maks 100 MB)'}, 413)
            return
        data = self.rfile.read(length)
        ctype = self.headers.get('Content-Type', '')
        suffix = '.wav'
        if 'ogg' in ctype:
            suffix = '.ogg'
        elif 'webm' in ctype:
            suffix = '.webm'
        elif 'mp3' in ctype or 'mpeg' in ctype:
            suffix = '.mp3'
        elif 'mp4' in ctype:
            suffix = '.m4a'
        try:
            text = transcribe_audio(data, suffix)
            self._json({'ok': True, 'text': text, 'lang': LANG})
        except Exception as err:  # noqa: BLE001
            self._json({'ok': False, 'message': str(err)}, 500)


def main():
    server = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print('STT server siap: http://<IP-PC>:%d/' % PORT)
    print('  whisper: %s' % (WHISPER_BIN or '(belum diatur)'))
    print('  model  : %s' % (WHISPER_MODEL or '(belum diatur)'))
    print('  ffmpeg : %s' % (find_ffmpeg() or '(tidak ditemukan)'))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
