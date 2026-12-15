# TikTok Quality — Browser Edition

A browser-based port of the MP4 metadata transformation implemented by [`BastienGimbert/tiktok-quality`](https://github.com/BastienGimbert/tiktok-quality). The page runs the Python implementation in Pyodide/WebAssembly, entirely in the visitor's browser. No TikTok login is used and the selected video is not uploaded to this project’s server.

## What it does

- Parses an MP4 container and expects an H.264/AVC video track.
- Applies the upstream transformation approach: adjusts MP4 sample/timing tables, strips selected NAL units from the first sample, and appends filler NAL units used as declared “ghost frames”.
- Rebuilds the MP4 container and lets the user save it, then upload it manually in TikTok.
- Does **not** re-encode pixels, increase actual resolution, or create genuine new visual frames. A 30 FPS source remains 30 FPS in real visual content. TikTok may ignore the metadata, reprocess the file, or reject it; improved upload quality is not guaranteed. Because the ghost samples are not ordinary visual frames, some media players may log decoder warnings or fail to preview the result.

## Run locally

```bash
npm install
npm run dev
```

## Deploy on GitHub Pages

1. Push the repository to a GitHub repository on branch `main`.
2. Open **Settings → Pages** and select **GitHub Actions** as the build/deploy source.
3. Push a commit or run the **Deploy TikTok Quality Browser to GitHub Pages** workflow from Actions.

The workflow builds the Vite site and deploys `dist/` to GitHub Pages.

## Browser notes

The first run downloads Pyodide from jsDelivr. Processing is local after the runtime and Python source files load. Browser memory use can be high because MP4 data is read and rebuilt in memory; this build applies a conservative 180 MB input limit. Safari/iOS and Android browser support can vary by device and available memory. Use a copy of the original file and test with a non-sensitive short clip first.

The upstream algorithm makes assumptions about MP4 box layout and audio edit lists. Some valid MP4 files (including HEVC/H.265, unusual track layouts, fragmented MP4, or unsupported edit lists) will fail. This project is an experimental port, not an official TikTok tool. A local sample MP4 passed container/stream inspection with `ffprobe`, but FFmpeg reported decode warnings on the deliberately inserted ghost samples. The TikTok upload result has not been verified.

## Attribution and license

The upstream project is Copyright (c) 2026 Bastien GIMBERT and is distributed under the MIT License. The upstream MIT license is included in `LICENSE`. The Python implementation under `public/python/tiktok_quality/` is adapted from that project. The browser UI and integration code in this repository are provided under MIT as well.
