import { mkdir, copyFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const sourceDir = resolve(root, 'node_modules/@ffmpeg/core/dist/umd');
const targetDir = resolve(root, 'public/ffmpeg');

await mkdir(targetDir, { recursive: true });
for (const file of ['ffmpeg-core.js', 'ffmpeg-core.wasm']) {
  await copyFile(resolve(sourceDir, file), resolve(targetDir, file));
  console.log(`Copied ${file} to public/ffmpeg/`);
}
