# 发布与维护

仓库准备好之后，按这里的步骤发布。不需要在本地保留任何私密文件：`.gitignore` 已经把本机路径、构建产物和开发台账挡在外面。

## 第一次推到 GitHub

```sh
# 1) 在 GitHub 上新建一个空仓库（不要勾选 README / .gitignore / license）
# 2) 指向它并推送
git remote add origin https://github.com/<you>/chet.git
git branch -M main
git push -u origin main
```

用 SSH 的话换成 `git@github.com:<you>/chet.git`。

## 仓库设置建议

| 项 | 值 |
| --- | --- |
| Description | `Run a local LLM on your own machine: desktop app, terminal, and a C++ engine.` |
| Topics | `local-llm` `llm` `desktop-app` `tauri` `react` `cuda` `hip` `metal` `mcp` `offline-ai` |
| License | MIT（GitHub 会从 `LICENSE` 自动识别） |
| Releases | 版本号与 `src/app/host/package.json` 保持一致（当前 `0.2.23`） |

## 打一个 release

```sh
git tag -a v0.2.23 -m "Chet 0.2.23"
git push origin v0.2.23
```

在 GitHub 的 Releases 页面基于这个 tag 创建发布，正文建议写三段：这一版改了什么、已知问题、升级需不需要重新下载引擎。

## 打 Windows 安装包

安装包用 Inno Setup，脚本在 `docs/insatller/build/Chet-Setup.iss`（不进仓库，因为它写死了本机路径）。
它从 `docs/insatller/build/_stage` 取文件。`_stage` 是可再生的暂存树，随交付一起清掉也没关系，
以 `dist/Chet` 为源重建即可（`build-report.json` 记着上次各组件字节数，对得上就说明摆对了）：

```
_stage/core      ← dist/Chet/{host, control, data, 启动 Chet.cmd}     ≈255 MB
_stage/shell     ← dist/Chet/Chet.exe                                  ≈17 MB
_stage/harness   ← dist/Chet/harness                                   ≈240 MB
_stage/node      ← dist/Chet/node                                      ≈90 MB
```

然后刷新暂存：

1. **刷新暂存**：把 `src/app/host/dist`（跳过 `*.map`）和 `src/app/host/server`（全量）覆盖到
   `_stage/core/host/` 下。这两步都必须整体替换——只覆盖会留下旧 hash 资源和缺模块的 server。
2. **确认 `_stage/shell/Chet.exe` 是文件**。它一旦是目录（暂存脚本容易多套一层），
   `[Files]` 的 `shell\*` 会把目录搬进 `{app}`，装出来 `{app}\Chet.exe` 是个文件夹，
   快捷方式指向文件夹，双击没反应，而编译期一点报错都没有。iss 里已经加了编译期断言挡这个。
3. **编译**：

   ```sh
   "E:/C/CTools/Windowstools/Inno Setup 7.1.0 汉化版/ISCC.exe" docs/insatller/build/Chet-Setup.iss
   ```

   约 85 秒（lzma2/max 压 630MB 到 114MB）。

4. **装一遍再上传**，别只看编译成功：

   ```powershell
   $p = Start-Process -FilePath 'Chet-Setup-0.2.23.exe' -PassThru -Wait -ArgumentList `
     '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/NOICONS','/MERGETASKS=!desktopicon',`
     "/DIR=$env:TEMP\chettest","/LOG=$env:TEMP\chettest.log"
   ```

   检查三件事：`{app}\Chet.exe` 是**文件**（不是目录）、`host\dist\index.html` 引用的 bundle
   与本次构建一致、启动后窗口能进主界面。`/MERGETASKS=!desktopicon` 是为了不在你的桌面上留快捷方式。

5. **上传**：

   ```sh
   gh release upload v0.2.23 docs/insatller/build/Chet-Setup-0.2.23.exe --clobber
   ```

Linux / macOS 的包要在对应平台上跑 `npm run tauri build`（targets 已在 `tauri.conf.json` 里配好
appimage / deb / dmg），Windows 上交叉编不出来。产物名是 `Chet-<版本>-<平台>.<后缀>`。

## 每次改动之后

```sh
python tools/smoke.py       # 守卫 + 单元测试
python tools/smoke_ui.py    # 加真实窗口度量（临时宿主，不碰你的数据）
git add -A && git commit -m "..."
```

两个入口都退出码 0 再推。`docs/.shots/`、`docs/.unit-out.txt` 这类中间产物不会进仓库。

跑 `smoke_ui.py` 前先关掉正在用的 Chet：它要独占 9339 调试端口，被占时会直接拒绝并退出（码 2），
不会硬量到别的窗口上。
