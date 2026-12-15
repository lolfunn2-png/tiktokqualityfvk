import './style.css';
import { FFmpeg } from '@ffmpeg/ffmpeg';

const $ = (id) => document.getElementById(id);
const input = $('videoInput');
const convertBtn = $('convertBtn');
const fileInfo = $('fileInfo');
const statusArea = $('statusArea');
const statusText = $('statusText');
const statusDetail = $('statusDetail');
const percent = $('percent');
const progressBar = $('progressBar');
const result = $('result');
const downloadBtn = $('downloadBtn');
let selectedFile = null;
let outputUrl = null;
let pyodidePromise = null;
let ffmpegPromise = null;
let busy = false;

const formatBytes = (bytes) => {
  const units = ['B', 'KB', 'MB', 'GB']; let n = bytes, i = 0;
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
  return `${n.toFixed(i ? 1 : 0)} ${units[i]}`;
};
function setStatus(title, detail = '', value = null) {
  statusArea.classList.remove('hidden'); statusText.textContent = title; statusDetail.textContent = detail;
  if (value !== null) { const v = Math.max(0, Math.min(100, Math.round(value))); percent.textContent = `${v}%`; progressBar.style.width = `${v}%`; }
}
function resetResult() {
  result.classList.add('hidden'); if (outputUrl) URL.revokeObjectURL(outputUrl); outputUrl = null;
}
function containsAscii(bytes, text) {
  const needle = new TextEncoder().encode(text);
  outer: for (let i = 0; i <= bytes.length - needle.length; i++) {
    for (let j = 0; j < needle.length; j++) if (bytes[i + j] !== needle[j]) continue outer;
    return true;
  }
  return false;
}
function isHevc(bytes) { return containsAscii(bytes, 'hvc1') || containsAscii(bytes, 'hev1'); }
function isMovFile(file) { return /\.mov$/i.test(file.name); }
input.addEventListener('change', () => {
  selectedFile = input.files?.[0] ?? null; resetResult();
  if (!selectedFile) { fileInfo.classList.add('hidden'); convertBtn.disabled = true; return; }
  fileInfo.replaceChildren(); fileInfo.classList.remove('hidden');
  const name = document.createElement('strong'); name.textContent = selectedFile.name;
  const size = document.createElement('span'); size.textContent = formatBytes(selectedFile.size);
  fileInfo.append(name, size); convertBtn.disabled = false; statusArea.classList.add('hidden');
});
$('dropzone').addEventListener('dragover', e => e.preventDefault());
$('dropzone').addEventListener('drop', e => {
  e.preventDefault(); const f = e.dataTransfer?.files?.[0]; if (!f || !/\.(mp4|m4v|mov)$/i.test(f.name)) return;
  const dt = new DataTransfer(); dt.items.add(f); input.files = dt.files; input.dispatchEvent(new Event('change'));
});

async function fetchText(path) {
  const url = new URL(`${import.meta.env.BASE_URL}${path}`, window.location.href);
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Gagal memuat modul: ${path}`);
  return response.text();
}
async function loadPython() {
  if (pyodidePromise) return pyodidePromise;
  pyodidePromise = (async () => {
    setStatus('Memuat runtime Python…', 'Pertama kali perlu mengunduh runtime WebAssembly. Tetap buka halaman.', 4);
    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js';
    script.crossOrigin = 'anonymous'; document.head.appendChild(script);
    await new Promise((resolve, reject) => { script.onload = resolve; script.onerror = () => reject(new Error('Runtime Python gagal dimuat. Periksa koneksi internet.')); });
    const py = await window.loadPyodide({ indexURL: 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/' });
    py.FS.mkdirTree('/app/tiktok_quality/mp4');
    const files = [
      ['python/tiktok_quality/__init__.py', '/app/tiktok_quality/__init__.py'],
      ['python/tiktok_quality/transform.py', '/app/tiktok_quality/transform.py'],
      ['python/tiktok_quality/mp4/__init__.py', '/app/tiktok_quality/mp4/__init__.py'],
      ['python/tiktok_quality/mp4/parser.py', '/app/tiktok_quality/mp4/parser.py'],
      ['python/tiktok_quality/mp4/builder.py', '/app/tiktok_quality/mp4/builder.py'],
    ];
    for (const [source, target] of files) py.FS.writeFile(target, await fetchText(source));
    await py.runPythonAsync("import sys; sys.path.insert(0, '/app'); from tiktok_quality import transform");
    return py;
  })().catch(error => { pyodidePromise = null; throw error; });
  return pyodidePromise;
}
async function fetchAsBlobURL(url, mimeType, label, start, end) {
  setStatus('Mengunduh komponen FFmpeg…', `${label}: menghubungi CDN. Jangan tutup halaman.`, start);
  const response = await fetch(url, { mode: 'cors', cache: 'force-cache' });
  if (!response.ok || !response.body) throw new Error(`Unduhan ${label} gagal (HTTP ${response.status}). Coba jaringan lain atau muat ulang halaman.`);
  const total = Number(response.headers.get('content-length')) || 0;
  const reader = response.body.getReader();
  const chunks = []; let received = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value); received += value.length;
    const detail = total ? `${label}: ${formatBytes(received)} / ${formatBytes(total)} diunduh.` : `${label}: ${formatBytes(received)} diunduh.`;
    const progress = total ? start + (received / total) * (end - start) : start;
    setStatus('Mengunduh komponen FFmpeg…', detail, progress);
  }
  return URL.createObjectURL(new Blob(chunks, { type: mimeType }));
}

async function loadFfmpeg() {
  if (ffmpegPromise) return ffmpegPromise;
  ffmpegPromise = (async () => {
    setStatus('Memuat pustaka konverter…', 'Menyiapkan modul FFmpeg yang sudah disertakan dalam aplikasi.', 8);
    const ffmpeg = new FFmpeg();
    ffmpeg.on('progress', ({ progress }) => {
      if (busy) setStatus('Mengonversi HEVC ke H.264…', 'Sedang membuat salinan AVC agar metode metadata asli dapat memprosesnya.', 10 + Math.max(0, Math.min(1, progress)) * 22);
    });
    const base = 'https://cdn.jsdelivr.net/npm/@ffmpeg/core@0.12.10/dist/umd';
    const coreURL = await fetchAsBlobURL(`${base}/ffmpeg-core.js`, 'text/javascript', 'FFmpeg core JS', 9, 11);
    const wasmURL = await fetchAsBlobURL(`${base}/ffmpeg-core.wasm`, 'application/wasm', 'FFmpeg WebAssembly', 11, 29);
    setStatus('Memuat mesin FFmpeg…', 'Unduhan selesai. Menyiapkan WebAssembly di memori perangkat; tahap ini bisa memerlukan waktu.', 30);
    await ffmpeg.load({ coreURL, wasmURL });
    URL.revokeObjectURL(coreURL); URL.revokeObjectURL(wasmURL);
    return ffmpeg;
  })().catch(error => { ffmpegPromise = null; throw error; });
  return ffmpegPromise;
}
async function normalizeMovToMp4(sourceBytes, hevc) {
  const ffmpeg = await loadFfmpeg();
  const inputName = 'source-video.mov';
  const outputName = 'normalized-video.mp4';
  await ffmpeg.writeFile(inputName, sourceBytes);
  setStatus(hevc ? 'Mengonversi MOV HEVC ke H.264…' : 'Menyiapkan kontainer MOV…', hevc ? 'Video di-encode ulang ke AVC agar kompatibel dengan metode metadata.' : 'Video H.264 dipindahkan ke kontainer MP4 tanpa encode ulang.', 12);
  const args = ['-i', inputName, '-map', '0:v:0', '-map', '0:a?'];
  if (hevc) {
    args.push('-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '16', '-pix_fmt', 'yuv420p', '-tag:v', 'avc1');
  } else {
    args.push('-c:v', 'copy');
  }
  args.push('-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-f', 'mp4', '-y', outputName);
  const code = await ffmpeg.exec(args);
  if (code !== 0) throw new Error('Gagal menyiapkan video MOV. Coba ekspor ulang sebagai MP4 H.264 atau gunakan klip lebih pendek.');
  const out = await ffmpeg.readFile(outputName);
  await ffmpeg.deleteFile(inputName); await ffmpeg.deleteFile(outputName);
  return new Uint8Array(out);
}
async function convertHevcToAvc(sourceBytes) {
  const ffmpeg = await loadFfmpeg();
  const inputName = 'source-hevc.mp4';
  const outputName = 'converted-avc.mp4';
  await ffmpeg.writeFile(inputName, sourceBytes);
  setStatus('Mengonversi HEVC ke H.264…', 'Video akan di-encode ulang dengan kualitas tinggi. Ini membutuhkan waktu dan ruang memori.', 12);
  const code = await ffmpeg.exec(['-i', inputName, '-map', '0:v:0', '-map', '0:a?', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '16', '-pix_fmt', 'yuv420p', '-tag:v', 'avc1', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-y', outputName]);
  if (code !== 0) throw new Error('FFmpeg gagal mengonversi HEVC. Coba video yang lebih pendek atau ekspor ulang sebagai MP4.');
  const out = await ffmpeg.readFile(outputName);
  await ffmpeg.deleteFile(inputName); await ffmpeg.deleteFile(outputName);
  return new Uint8Array(out);
}

convertBtn.addEventListener('click', async () => {
  if (!selectedFile || busy) return;
  if (!/\.(mp4|m4v|mov)$/i.test(selectedFile.name)) { setStatus('Format belum didukung', 'Pilih file MP4, M4V, atau MOV.', 0); return; }
  if (selectedFile.size > 120 * 1024 * 1024) {
    setStatus('File terlalu besar untuk proses browser', 'Batas input 120 MB, terutama karena konversi HEVC membutuhkan memori tambahan. Coba klip lebih pendek atau gunakan komputer.', 0); return;
  }
  busy = true; convertBtn.disabled = true; resetResult();
  const inputPath = '/tmp/tiktok-quality-input.mp4'; const outputPath = '/tmp/tiktok-quality-output.mp4';
  try {
    const originalBytes = new Uint8Array(await selectedFile.arrayBuffer());
    const hevc = isHevc(originalBytes);
    let workingBytes = originalBytes;
    let converted = false;
    let normalizedMov = false;
    if (isMovFile(selectedFile)) {
      setStatus('File MOV terdeteksi', 'Menyiapkan kontainer MP4 agar dapat dibaca oleh pemroses.', 6);
      workingBytes = await normalizeMovToMp4(originalBytes, hevc);
      converted = hevc;
      normalizedMov = true;
    } else if (hevc) {
      setStatus('Video HEVC terdeteksi', 'Mengonversi ke H.264/AVC terlebih dahulu. File asli tidak diubah.', 6);
      workingBytes = await convertHevcToAvc(originalBytes);
      converted = true;
    }
    const py = await loadPython();
    setStatus('Membaca MP4…', 'Memeriksa struktur kontainer video.', 38);
    py.FS.writeFile(inputPath, workingBytes);
    const multiplier = Number($('multiplier').value);
    setStatus('Menjalankan transformasi metadata…', 'Tidak ada re-encode pada tahap metadata; jangan tutup tab.', 48);
    py.globals.set('input_path_js', inputPath); py.globals.set('output_path_js', outputPath); py.globals.set('multiplier_js', multiplier);
    const json = await py.runPythonAsync(`import json\nstats = transform(input_path_js, output_path_js, multiplier=multiplier_js, verbose=False)\njson.dumps(stats)`);
    setStatus('Menyiapkan file hasil…', 'Menyalin MP4 hasil transformasi.', 90);
    const out = py.FS.readFile(outputPath); const copy = new Uint8Array(out.length); copy.set(out);
    const blob = new Blob([copy], { type: 'video/mp4' }); outputUrl = URL.createObjectURL(blob);
    downloadBtn.href = outputUrl; downloadBtn.download = `${selectedFile.name.replace(/\.(mp4|m4v|mov)$/i, '')}-tiktok-quality.mp4`;
    const stats = JSON.parse(json);
    $('resultInfo').textContent = `${formatBytes(blob.size)} · ${stats.original_frames.toLocaleString('id-ID')} frame asli → ${stats.declared_frames.toLocaleString('id-ID')} frame terdeklarasi (${stats.multiplier}×)` + (converted ? ' · HEVC dikonversi ke H.264 (re-encode)' : normalizedMov ? ' · MOV → MP4 (video tanpa re-encode)' : ' · H.264 asli');
    result.classList.remove('hidden');
    setStatus('Transformasi selesai', converted ? 'Simpan hasilnya lalu upload manual ke TikTok. HEVC di-encode ulang ke H.264.' : normalizedMov ? 'Simpan hasilnya lalu unggah manual ke TikTok. Video H.264 tidak di-encode ulang.' : 'Simpan file lalu unggah secara manual lewat aplikasi TikTok.', 100);
  } catch (error) {
    console.error(error);
    const message = String(error?.message || error).replace(/^PythonError:\s*/, '').slice(0, 350);
    setStatus('Transformasi gagal', `${message} MOV/HEVC diproses melalui FFmpeg; jika tetap gagal, struktur atau codec video mungkin belum didukung.`, 0);
  } finally {
    try { const py = await pyodidePromise; py.FS.unlink(inputPath); } catch {}
    try { const py = await pyodidePromise; py.FS.unlink(outputPath); } catch {}
    busy = false; convertBtn.disabled = !selectedFile;
  }
});
window.addEventListener('beforeunload', () => { if (outputUrl) URL.revokeObjectURL(outputUrl); });
