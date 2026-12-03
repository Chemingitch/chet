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

在 GitHub 的 Releases 页面基于这个 tag 创建发布，附件按系统命名：

```
Chet-0.2.23-windows-x64-setup.exe
Chet-0.2.23-linux-x86_64.AppImage
Chet-0.2.23-macos-arm64.dmg
```

正文建议写三段：这一版改了什么、已知问题、升级需不需要重新下载引擎。

## 每次改动之后

```sh
python tools/smoke.py       # 守卫 + 单元测试
python tools/smoke_ui.py    # 加真实窗口度量（临时宿主，不碰你的数据）
git add -A && git commit -m "..."
```

两个入口都退出码 0 再推。`docs/.shots/`、`docs/.unit-out.txt` 这类中间产物不会进仓库。

跑 `smoke_ui.py` 前先关掉正在用的 Chet：它要独占 9339 调试端口，被占时会直接拒绝并退出（码 2），
不会硬量到别的窗口上。
