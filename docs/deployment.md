# Website deployment

[English homepage](https://dominciyue.github.io/codex-flow/) · [中文官网](https://dominciyue.github.io/codex-flow/zh/) · [简体中文](#简体中文)

The website runs on GitHub Pages over HTTPS. This repository uses **Settings → Pages → Deploy from a branch → gh-pages → / (root)**. GitHub serves a new snapshot after that branch updates. Pushing to `main` runs project tests and leaves the live website unchanged. See [GitHub's publishing source guide](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).

## Build locally

From a source checkout with Python 3.11+ run the following commands. No npm install, build service or server-side Python application is needed for the hosted site.

```sh
python scripts/build_site.py
python -m http.server 8000 --bind 127.0.0.1 --directory build/site
```

Open [the local homepage](http://127.0.0.1:8000/), then try `/zh/`, `/demo/`, `/zh/demo/`, and `/schedule.en.html`. Stop the preview with Ctrl+C.

- The [shared page template](../site/index.html) uses `site/copy.json`, `site/style.css` and `site/demo.js`. The homepage adds [the introduction](../site/home.html) and [original flight illustration](../site/flight.svg). The Manrope Latin font is embedded with its [SIL Open Font License](../site/Manrope-OFL.txt). The browser can remember a light or dark theme.
- Both views load two public examples embedded by [the builder](../scripts/build_site.py). The build runs the Python planner for all six limits in both languages and generates each task brief using the CLI's prompt function. On the homepage `?view=3.1.map#workflow` selects a scenario. Older `?limit=3&shared=1&task=map` links still open the expanded view.
- The [first review](https://dominciyue.github.io/codex-flow/#case) shares `web/walkthrough.js` and `web/walkthrough.css` with the local board. The builder embeds both handoff states from `workbench/walkthrough.py`. The public exercise needs no API and retains no answers on reload.
- Static schedules use the same renderer as `codex-flow capacity --out schedule.html`. The public build uses only the example plans in this checkout. Private plans, state and receipts have no place on the Pages branch.
- Set `URL` (including the trailing slash) and `REPO` in the builder for a fork. Check the wheel and ZIP release links before publishing. Regenerate the two preview cards using the [verification notes](../VERIFICATION.md#public-demo).

## Publish an update

The publisher targets an existing dedicated `gh-pages` branch. A fork can initialize an empty branch in a separate checkout and choose its publishing source in GitHub Pages. The branch must contain only site files from the [allowlist](../scripts/publish_site.py). A branch with a custom `CNAME` or any other unknown file will be rejected to avoid deleting it.

```sh
python scripts/publish_site.py
python scripts/publish_site.py --push
```

The first command performs a local dry run. The second needs Git, a configured commit identity and push access to the repository. It rebuilds from the **current checkout** in a clean temporary directory. Review any local edits and publish the matching release first. It fetches the current Pages commit, checks the previous tree and pushes a normal child commit. It never stages your project, uploads stale files from `build/site`, or force-pushes. Use `--remote` only for a trusted alternate repository URL or bare path.

A successful push starts deployment. Check the [Pages deployment run](https://github.com/dominciyue/codex-flow/actions/workflows/pages/pages-build-deployment) and load both language routes. With GitHub CLI, run `gh api repos/dominciyue/codex-flow/pages` and `gh api repos/dominciyue/codex-flow/pages/builds/latest` to inspect the source, status and deployed commit. To roll back, publish from the previous trusted source checkout so the branch retains the release history.

## 简体中文

[中文首页](https://dominciyue.github.io/codex-flow/zh/) 和[排程演示](https://dominciyue.github.io/codex-flow/zh/demo/) 由 GitHub Pages 托管。仓库的 **Settings → Pages** 已配置从 `gh-pages` 分支根目录发布，启用 HTTPS。合并到 `main` 只会触发项目测试。网站在推送 `gh-pages` 后才会更新。

1. 在源码目录运行 `python scripts/build_site.py`，生成结果位于 `build/site/`。首页和独立演示共用 `site/index.html`、`site/copy.json`、`site/style.css` 和 `site/demo.js`，首页额外载入 `site/home.html` 和 `site/flight.svg`。构建时用本地调度器和简报生成函数处理公开示例。
2. 运行 `python -m http.server 8000 --bind 127.0.0.1 --directory build/site`，访问 [本地中文版](http://127.0.0.1:8000/zh/)。正式站点只需要静态文件，无需常驻服务器进程。
3. 运行 `python scripts/publish_site.py` 离线预演，核对 12 个文件。发布前确认当前源码、版本和下载链接正确。脚本会重新构建，当前工作区对模板和示例的未提交修改也会影响结果。
4. 运行 `python scripts/publish_site.py --push`，使用当前仓库的 Git 身份和远程权限推送到已有的 `gh-pages`。它使用独立的临时目录，不切换当前分支，不强推，遇到未知文件或并发更新会停止。
5. 在 GitHub Actions 中确认 Pages 发布成功，再打开中英文首页和演示页。可用 `gh api repos/dominciyue/codex-flow/pages/builds/latest` 查看实际部署的提交。

如果是自己的 fork，请在构建脚本中调整 `URL` 与 `REPO`，准备独立的空 `gh-pages` 分支，设置发布来源，再运行上述步骤。
