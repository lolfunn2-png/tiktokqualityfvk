import './style.css';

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
  e.preventDefault(); const f = e.dataTransfer?.files?.[0]; if (!f || !/\.mp4$/i.test(f.name)) return;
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
    script.crossOrigin = 'anonymous';
    document.head.appendChild(script);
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

convertBtn.addEventListener('click', async () => {
  if (!selectedFile || busy) return;
  if (!/\.mp4$/i.test(selectedFile.name)) { setStatus('Format belum didukung', 'Pilih file MP4 H.264/AVC.', 0); return; }
  if (selectedFile.size > 180 * 1024 * 1024) {
    setStatus('File terlalu besar untuk ponsel', 'Batas aman awal 180 MB karena proses membutuhkan beberapa salinan data di memori. Coba file yang lebih kecil atau gunakan komputer.', 0); return;
  }
  busy = true; convertBtn.disabled = true; resetResult();
  const inputPath = '/tmp/tiktok-quality-input.mp4'; const outputPath = '/tmp/tiktok-quality-output.mp4';
  try {
    const py = await loadPython();
    setStatus('Membaca MP4…', 'Memeriksa struktur kontainer video.', 18);
    const bytes = new Uint8Array(await selectedFile.arrayBuffer());
    py.FS.writeFile(inputPath, bytes);
    const multiplier = Number($('multiplier').value);
    setStatus('Menjalankan transformasi metadata…', 'Tidak ada proses re-encode; tunggu sampai selesai dan jangan tutup tab.', 35);
    py.globals.set('input_path_js', inputPath); py.globals.set('output_path_js', outputPath); py.globals.set('multiplier_js', multiplier);
    const json = await py.runPythonAsync(`import json\nstats = transform(input_path_js, output_path_js, multiplier=multiplier_js, verbose=False)\njson.dumps(stats)`);
    setStatus('Menyiapkan file hasil…', 'Menyalin MP4 hasil transformasi.', 90);
    const out = py.FS.readFile(outputPath);
    const copy = new Uint8Array(out.length); copy.set(out);
    const blob = new Blob([copy], { type: 'video/mp4' }); outputUrl = URL.createObjectURL(blob);
    downloadBtn.href = outputUrl; downloadBtn.download = `${selectedFile.name.replace(/\.mp4$/i, '')}-tiktok-quality.mp4`;
    const stats = JSON.parse(json);
    $('resultInfo').textContent = `${formatBytes(blob.size)} · ${stats.original_frames.toLocaleString('id-ID')} frame asli → ${stats.declared_frames.toLocaleString('id-ID')} frame terdeklarasi (${stats.multiplier}×)`;
    result.classList.remove('hidden');
    setStatus('Transformasi selesai', 'Simpan file lalu unggah secara manual lewat aplikasi TikTok.', 100);
  } catch (error) {
    console.error(error);
    const message = String(error?.message || error).replace(/^PythonError:\s*/, '').slice(0, 350);
    setStatus('Transformasi gagal', `${message} Pastikan file MP4 memakai H.264/AVC dan struktur MP4 yang didukung.`, 0);
  } finally {
    try { const py = await pyodidePromise; py.FS.unlink(inputPath); } catch {}
    try { const py = await pyodidePromise; py.FS.unlink(outputPath); } catch {}
    busy = false; convertBtn.disabled = !selectedFile;
  }
});
window.addEventListener('beforeunload', () => { if (outputUrl) URL.revokeObjectURL(outputUrl); });
