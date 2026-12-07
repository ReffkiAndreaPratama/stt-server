/* STT - logika: rekam dari mikrofon HP / unggah file, kirim ke server */
(function () {
  'use strict';

  const state = { recorder: null, chunks: [], file: null, recording: false, startedAt: 0, timer: null };

  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));

  let toastTimer = null;
  function toast(message, isError) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.toggle('error', !!isError);
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
  }

  function fmtTime(sec) {
    return Math.floor(sec / 60) + ':' + String(Math.floor(sec % 60)).padStart(2, '0');
  }

  function setReady(file, label) {
    state.file = file;
    $('#transcribeBtn').disabled = !file;
    $('#preview').hidden = !file;
    if (file) {
      const audio = $('#audioPlayer');
      if (audio.src) URL.revokeObjectURL(audio.src);
      audio.src = URL.createObjectURL(file);
    }
    $('#recTitle').textContent = label || 'Siap ditranskripsi';
    $('#recSub').textContent = file ? (file.name || 'rekaman') + ' · ' + (file.size / 1024).toFixed(0) + ' KB' : 'Tekan untuk merekam';
  }

  // ---------------- rekam dari mikrofon ----------------
  $('#recBtn').addEventListener('click', async () => {
    if (state.recording) {
      state.recorder.stop();
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      toast('Browser ini tidak mendukung mikrofon', true);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      state.chunks = [];
      recorder.ondataavailable = (e) => { if (e.data.size) state.chunks.push(e.data); };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        state.recording = false;
        clearInterval(state.timer);
        $('#recBtn').classList.remove('recording');
        const blob = new Blob(state.chunks, { type: recorder.mimeType || 'audio/webm' });
        const file = new File([blob], 'rekaman.webm', { type: blob.type });
        setReady(file, 'Rekaman siap');
      };
      recorder.start();
      state.recorder = recorder;
      state.recording = true;
      state.startedAt = Date.now();
      $('#recBtn').classList.add('recording');
      $('#recTime').textContent = '0:00';
      state.timer = setInterval(() => {
        $('#recTime').textContent = fmtTime((Date.now() - state.startedAt) / 1000);
      }, 250);
    } catch (err) {
      toast('Mikrofon ditolak: ' + err.message, true);
    }
  });

  // ---------------- pilih file ----------------
  $('#pickBtn').addEventListener('click', () => $('#fileInput').click());
  $('#fileInput').addEventListener('change', () => {
    const file = $('#fileInput').files[0];
    if (file) setReady(file, 'File siap');
  });

  // ---------------- transkripsi ----------------
  function addResult(text, meta, isError) {
    const target = $('#results');
    if (target.querySelector('.empty')) target.innerHTML = '';
    const el = document.createElement('div');
    el.className = 'result';
    el.innerHTML = `<div class="meta"><span>${esc(meta)}</span><span>${new Date().toLocaleTimeString('id-ID')}</span></div>
      <div class="text ${text ? '' : 'empty-text'}">${esc(text || '(tidak ada teks terdeteksi)')}</div>
      ${text ? '<button class="btn btn-ghost copy">Salin teks</button>' : ''}`;
    if (isError) el.style.borderColor = 'var(--red)';
    const copy = el.querySelector('.copy');
    if (copy) {
      copy.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(text); toast('Disalin'); } catch (err) { toast('Gagal menyalin', true); }
      });
    }
    target.prepend(el);
  }

  $('#transcribeBtn').addEventListener('click', async () => {
    const file = state.file;
    if (!file) return;
    const btn = $('#transcribeBtn');
    btn.disabled = true;
    btn.textContent = 'Memproses…';
    try {
      const res = await fetch('/api/transcribe', { method: 'POST', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file });
      const data = await res.json();
      if (!res.ok || !data.ok) throw new Error(data.message || 'HTTP ' + res.status);
      addResult(data.text, 'bahasa ' + (data.lang || '?'));
      toast('Transkripsi selesai');
    } catch (err) {
      addResult('Gagal: ' + err.message, 'error', true);
      toast('Gagal mentranskripsi', true);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Transkripsi';
    }
  });

  $('#clearBtn').addEventListener('click', () => {
    $('#results').innerHTML = '<p class="empty">Belum ada hasil.</p>';
  });

  // ---------------- info ----------------
  (async function init() {
    try {
      const info = await fetch('/api/info', { cache: 'no-store' }).then((r) => r.json());
      const ready = !!info.whisper && !!info.model && !!info.ffmpeg;
      $('#led').className = 'led' + (ready ? ' on' : '');
      $('#modelText').textContent = ready
        ? (info.model || 'model') + ' · ' + info.lang
        : 'server belum lengkap (whisper/ffmpeg)';
    } catch (err) {
      $('#modelText').textContent = 'server tidak merespons';
    }
  })();
})();
