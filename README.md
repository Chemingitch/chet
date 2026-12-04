<p align="center">
  <img src="docs/media/chet/home.png" width="920" alt="Chet 桌面应用首页">
</p>

<h1 align="center">Chet</h1>

<p align="center">
  <b>在自己电脑上跑一个属于你的 AI。</b><br>
  对话、写代码、看图，全部在本机完成。
</p>

<p align="center">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-2b2b2b" alt="平台">
  <img src="https://img.shields.io/badge/license-MIT-0ab887" alt="MIT">
  <img src="https://img.shields.io/badge/tests-2489%20%C2%B7%200%20fail-0ab887" alt="测试">
  <img src="https://img.shields.io/badge/%E7%95%8C%E9%9D%A2-10%20%E7%A7%8D%E8%AF%AD%E8%A8%80-6b7bd6" alt="语言">
</p>

---

## 这是什么

Chet 把一个大语言模型装进你自己的电脑：模型权重、推理、对话记录都在本机，不经过任何账号或云端。

它由三部分组成：

- **桌面应用** —— 一个窗口，装好就能用。深色界面、玻璃质感，可以调界面透明度和字号。
- **终端** —— `chgent launch` 一条命令起模型；同时提供 OpenAI 与 Anthropic 兼容接口，Claude Code、Codex CLI、OpenCode 这类工具可以直接连上来。
- **推理引擎** —— C++ 写的本地引擎，支持 CUDA、HIP、SYCL、Metal，把模型跑在显卡上，显存不够时借系统内存和 SSD。

## 界面

<table>
<tr>
<td width="50%"><img src="docs/media/chet/home.png" alt="首页：问候、统计、输入框"><br><sub>首页。会话统计、活跃热力图和输入框在同一屏。</sub></td>
<td width="50%"><img src="docs/media/chet/mcp.png" alt="扩展页：MCP 服务器列表"><br><sub>工具服务器。每一行是一个 MCP 服务，可开关、可编辑。</sub></td>
</tr>
<tr>
<td colspan="2"><img src="docs/media/chet/models.png" alt="设置：模型与下载"><br><sub>模型页。当前引擎、显存占用、模型目录和可下载的量化包。</sub></td>
</tr>
</table>

## 能做什么

| 能力 | 说明 |
| --- | --- |
| **本地对话** | 模型跑在本机显卡上，断网也能聊。上下文、草稿、历史都留在本地。 |
| **写代码** | 对话里直接给代码块，可以开实时预览；文件夹对话会按你选的工作区落盘。 |
| **看图** | 支持图片输入的多模态模型，拖进对话即可。 |
| **技能** | 一个文件夹一个技能（`SKILL.md` + 脚本）。在「拓展 → 技能」里从本地目录导入，可多选、可开关。 |
| **MCP 工具服务器** | 接本地或远程的 MCP 服务；也可以直接粘一个 GitHub 仓库地址，自动识别启动命令和环境变量。 |
| **模型下载源** | 四个源可切换：HF 镜像（默认）、魔搭、Hugging Face 官方、Gitee AI。支持粘贴仓库 ID、勾选文件、断点续传。 |
| **多语言界面** | 中文、英语、日语、韩语、德语、法语、西班牙语、葡萄牙语、俄语、希伯来语。 |
| **外观** | 深色 / 浅色跟随系统；玻璃透明度、内容字号各一个滑杆，全局生效。 |

## 跑在什么硬件上

| 硬件 | 说明 |
| --- | --- |
| NVIDIA GeForce RTX 20 / 30 / 40 / 50 系列 | Windows、Linux |
| AMD Radeon RX 6000 / 7000 / 9000 系列 | Windows、Linux；RX 6000 为实验支持 |
| AMD Ryzen AI Max（Strix Halo） | Windows、Linux |
| Intel Arc | Linux |
| Apple Silicon（M1 及以后） | macOS 15 及以上 |
| NVIDIA DGX Spark | Linux |

显存不够也能跑：引擎会把一部分专家权重放在系统内存或 SSD 上，用速度换容量。

## 跑哪些模型

- **Qwen3.8-Flash-Next** —— 默认推荐。有多种量化包，按内存和显存挑。
- **Qwen3.6-35B-A3B** —— MoE 架构，同一条引擎路径。
- **Tencent Hy4-Flash** —— 按内存分档（SQ-64 / SQ-96 / SQ-128）。
- **Ornith-1.5-35B-A3B** —— 与 Qwen3.6 同架构。
- **Inkling 2 Mini** —— 小卡友好，4 GiB 显存就能起步。

## 安装

**桌面应用**：从 [Releases](https://github.com/Chemingitch/chet/releases/latest) 下载 Windows 安装包（当前用户安装，不需要管理员权限）→ 选模型 → 开始聊。首次启动会按你的显卡下载对应引擎。

> Linux 与 macOS 目前需要从源码构建（见下），或者直接跑终端版。

**终端**：

```sh
chgent launch
```

按提示下载并启动模型。连到你的编辑器 / Agent 工具：

```sh
chgent connect
```

## 从源码构建

桌面应用的前端是 React + Vite，宿主是 Node，外壳是 Tauri。

```sh
cd src/app/host
npm ci
npm run build        # 产出 dist/
npm run serve        # 宿主 + 已构建的界面
```

只看界面、不碰真模型：

```sh
npm run preview:ui   # 模拟的硬件与模型，临时目录，不碰你的数据
```

完整源码在 [`src/`](src/)，安装与硬件细节见 [`src/docs/INSTALL.md`](src/docs/INSTALL.md)。

## 仓库结构

```
.
├── src/                   完整源码（应用、终端、引擎、文档）
│   ├── app/desktop/       Tauri 外壳
│   ├── app/host/          Node 宿主 + React 界面
│   ├── terminal/          chgent 命令行
│   ├── engine/            C++ / CUDA / HIP / SYCL / Metal 推理引擎
│   └── docs/              安装、模型、硬件、故障排查
├── tools/                 质量工具（冒烟、窗口度量、隔离跑道）
├── bug-guards.json        源码守卫清单：每条是一次历史缺陷的「修法还在」断言
└── docs/media/chet/       本文档使用的界面截图
```

## 质量

这个仓库不靠「看起来能跑」交付。三层检查，一条命令：

```sh
python tools/smoke.py          # 源码守卫 + 单元测试
python tools/smoke_ui.py       # 再起一个临时宿主和浏览器，跑真实窗口度量
```

| 层 | 现在 | 说明 |
| --- | --- | --- |
| 源码守卫 | **170 / 170** | 每条守卫是一个历史缺陷的「修法还在源码里」断言 |
| 单元测试 | **2489 项 / 0 失败** | 2340 通过，149 项因本机缺模型或显卡跳过 |
| 窗口度量 | **12 / 12** | 在真浏览器里量盒子、读 computed style，不看代码猜 |

`smoke_ui.py` 用临时 `STRATA_HOME` 起一个隔离实例，不会动你正在用的对话和设置。

## 和 Strata 的关系

Chet 基于 [Strata](https://github.com/Niko1221/Strata)（MIT）构建。引擎、终端、安装流程来自上游；本仓库的改动集中在 `src/app/host`：界面与主题、技能库、MCP 服务器管理、多语言文案，以及一整套本地验收工具。

上游的版权声明保留在 [`LICENSE`](LICENSE) 与 [`src/LICENSE`](src/LICENSE)。模型权重与第三方组件各有自己的许可，见 [`src/docs/HOW_IT_WORKS.md`](src/docs/HOW_IT_WORKS.md)。

## 许可

[MIT](LICENSE)
