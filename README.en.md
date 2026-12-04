<p align="center">
  <img src="docs/media/chet/home.png" width="920" alt="Chet desktop app">
</p>

<h1 align="center">Chet</h1>

<p align="center">
  <b>Run powerful AI on your own computer.</b><br>
  Chat, code and work with images, locally.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-2b2b2b" alt="Platforms">
  <img src="https://img.shields.io/badge/license-MIT-0ab887" alt="MIT">
  <img src="https://img.shields.io/badge/tests-2489%20%C2%B7%200%20fail-0ab887" alt="Tests">
</p>

---

## What this is

Chet puts a large language model on your own machine: weights, inference and chat history all stay local. No account, no cloud.

Three parts:

- **Desktop app** — one window, ready to use. Dark glass UI with global transparency and font-size controls.
- **Terminal** — `chgent launch` starts a model; OpenAI- and Anthropic-compatible APIs let Claude Code, Codex CLI, OpenCode and similar tools connect.
- **Engine** — C++ inference engine with CUDA, HIP, SYCL and Metal backends. Experts spill to system RAM and SSD when VRAM runs short.

## Screens

| | |
| --- | --- |
| ![Home](docs/media/chet/home.png) | ![MCP servers](docs/media/chet/mcp.png) |
| Home: greeting, stats, heatmap and composer | Extensions: MCP tool servers, each switchable |
| ![Models](docs/media/chet/models.png) | |

## Features

| | |
| --- | --- |
| **Local chat** | Runs on your GPU; works offline. History and drafts stay on disk. |
| **Code** | Code blocks with live preview; folder chats write into the workspace you pick. |
| **Images** | Multimodal models accept images dropped into the conversation. |
| **Skills** | One folder per skill (`SKILL.md` plus scripts). Import from disk, multi-select, toggle. |
| **MCP servers** | Local or remote MCP tools; paste a GitHub repo URL and Chet fills in the command and env vars. |
| **10 UI languages** | Chinese, English, Japanese, Korean, German, French, Spanish, Portuguese, Russian, Hebrew. |
| **Appearance** | Follows the system theme; one slider for glass transparency, one for content font size. |

## Hardware

| Hardware | Notes |
| --- | --- |
| NVIDIA GeForce RTX 20 / 30 / 40 / 50 | Windows, Linux |
| AMD Radeon RX 6000 / 7000 / 9000 | Windows, Linux; RX 6000 experimental |
| AMD Ryzen AI Max (Strix Halo) | Windows, Linux |
| Intel Arc | Linux |
| Apple Silicon (M1+) | macOS 15+ |
| NVIDIA DGX Spark | Linux |

## Models

Qwen3.8-Flash-Next (default), Qwen3.6-35B-A3B, Tencent Hy4-Flash, Ornith-1.5-35B-A3B, Inkling 2 Mini.

## Install

**Desktop app** — download the Windows installer from [Releases](https://github.com/Chemingitch/chet/releases/latest) (per-user install, no admin rights) → pick a model → start chatting. The engine for your GPU downloads on first launch.

> Linux and macOS: build from source (below), or use the terminal.

## Build from source

```sh
cd src/app/host
npm ci
npm run build
npm run serve
```

UI only, with simulated hardware and models:

```sh
npm run preview:ui
```

Full source lives in [`src/`](src/); see [`src/docs/INSTALL.md`](src/docs/INSTALL.md).

## Repository layout

```
src/            full source: app, terminal, engine, docs
  app/desktop/  Tauri shell
  app/host/     Node host + React UI
  terminal/     chgent CLI
  engine/       C++ / CUDA / HIP / SYCL / Metal engine
tools/          quality tooling (smoke, window measurements, isolated runner)
bug-guards.json source guards: one assertion per historical defect
docs/media/     screenshots used by this README
```

## Quality

```sh
python tools/smoke.py          # source guards + unit tests
python tools/smoke_ui.py       # plus a temporary host and browser for real window measurements
```

| Layer | Now | What it means |
| --- | --- | --- |
| Source guards | **170 / 170** | Each guard asserts a past defect's fix is still in the source |
| Unit tests | **2489 tests / 0 failing** | 2340 pass; 149 skip when this machine lacks a model or GPU |
| Window measurements | **12 / 12** | Measured in a real browser, not inferred from code |

`smoke_ui.py` runs against a temporary `STRATA_HOME`, so your own chats and settings are untouched.

## Relationship to Strata

Chet is built on [Strata](https://github.com/Niko1221/Strata) (MIT). Engine, terminal and install flow come from upstream; this repository's changes are concentrated in `src/app/host`: UI and theme, the skill library, MCP server management, translations, and the local verification tooling.

Upstream copyright notices are kept in [`LICENSE`](LICENSE) and [`src/LICENSE`](src/LICENSE).

## License

[MIT](LICENSE)
