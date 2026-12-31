# Should Click split a long word to fit ten columns?

[中文复现](#中文复现) · [Upstream change](https://github.com/pallets/click/pull/3902) · [Try the review skill](skill.md)

A line in a command’s help text exceeds the requested width. Would you ask the author to enforce a hard limit? This is a practice review of a real Click change. The objection is hypothetical. Click’s maintainers did not supply a review or endorse this tool.

## Check the behavior

I ran the same `wrap_text` call on the parent and the changed revision with Python 3.12. Each box below shows the actual line breaks for `Visit Llanfairpwllgwyngyll in Wales.` at width 10.

Before · [8abb77a](https://github.com/pallets/click/commit/8abb77a8432e03ed14a95f972b44f905279415a7)

```text
Visit Llan
fairpwllgw
yngyll in
Wales.
```

After · [a46a95c](https://github.com/pallets/click/commit/a46a95c733d0ed72f63cd2915f2bc4a09a7179f9)

```text
Visit
Llanfairpwllgwyngyll
in Wales.
```

## Reconcile the three briefs

Codex Flow included all six changed paths. It generated three read-only briefs. The reasoning below comes from reviewing the cited evidence.

| Brief | Evidence | Effect on the decision |
| --- | --- | --- |
| `source-1` | [Wrapper options](https://github.com/pallets/click/blob/a46a95c733d0ed72f63cd2915f2bc4a09a7179f9/src/click/formatting.py#L77-L78) disable splitting long words and breaking at hyphens. | Reproduces the overflow. On its own this cannot establish intent. |
| `tests` | [Regression cases](https://github.com/pallets/click/blob/a46a95c733d0ed72f63cd2915f2bc4a09a7179f9/tests/test_formatting.py#L499-L527) expect an intact long word at width 10. | A hard limit would reintroduce the failure these tests guard against. |
| `config` | [Public documentation](https://github.com/pallets/click/blob/a46a95c733d0ed72f63cd2915f2bc4a09a7179f9/docs/documentation.md#L240-L245) allows a long token to exceed the requested width. | The behavior matches the documented contract. |

**No change.** Keep the whole word. If a bug report concerns a specific terminal, capture the raw output and the terminal’s column count before investigating display wrapping. This replay exercised one function on two revisions. It did not test a terminal emulator or run Click’s full suite.

## Reproduce in an empty directory

With Git and the [CLI](../README.md#review-your-changes) installed, start in a new, empty directory. These commands create a separate checkout and apply the change only to that checkout’s working tree. No upstream code is run by the preview.

```sh
git init click-replay
cd click-replay
git fetch --no-tags --depth=2 https://github.com/pallets/click.git a46a95c733d0ed72f63cd2915f2bc4a09a7179f9
git checkout --detach 8abb77a8432e03ed14a95f972b44f905279415a7
git restore --source=a46a95c733d0ed72f63cd2915f2bc4a09a7179f9 --worktree -- .
codex-flow brief --changed --json
```

Look for `coverage.included` and `coverage.total` both equal to 6. Try asking your agent to judge the hard-limit claim before reading the table. For a separate behavioral check, inspect and trust the upstream Python sources first. Run the following inside the fresh checkout to compare the two revisions. This executes Click code and creates a detached sibling checkout for the parent.

```sh
git worktree add --detach ../click-before HEAD
python -I -S -B -c "import sys; sys.path.insert(0, '../click-before/src'); from click.formatting import wrap_text; print(wrap_text('Visit Llanfairpwllgwyngyll in Wales.', width=10))"
python -I -S -B -c "import sys; sys.path.insert(0, 'src'); from click.formatting import wrap_text; print(wrap_text('Visit Llanfairpwllgwyngyll in Wales.', width=10))"
```

## 中文复现

这是基于 Click 真实改动的模拟审查。假设审查者提出“设定宽度为 10，所有行都必须控制在 10 列以内”。同一个长地名在修复前被拆成了三段，修复后独占一行，超过了限制。上面的两段文本是实际运行结果。

在空目录中依次执行第一组命令，最后一行可追加 `--lang zh`。简报应覆盖全部 6 个文件。第二组命令会执行上游 Python 代码，只在检查并信任源码后运行。

- **实现**关闭长词和连字符处分割，解释了现象。
- **测试**明确要求宽度为 10 时保留完整单词。强制截断会破坏这个用例。
- **文档**允许长词超宽。因此这条意见应判为**无需修改**。如果问题来自某个终端的实际显示，还需确认原始输出和终端列宽。

本次只运行了两个版本的单个函数，没有运行 Click 完整测试套件，也没有核验终端渲染。此案例不代表 Click 团队的使用或评价。
