# plan-relay

把计划交给另一个 Agent（Cursor、Codex、子 Agent、新会话）去执行时，让规划时知道的东西不在交接中丢掉，并且能在接回时用命令核实对方到底做了什么。

它由两个 skill 加两个小工具组成：

| 组件 | 作用 |
|---|---|
| `plan-relay` skill | 规划方用。先「逼问」把隐含的决策和过往踩坑挖出来，再写成一个可校验的 `.plan-dossier/` 目录 |
| `relay-intake` skill | 接回方用。校验、重跑验收、对比改动范围、读交接，把这轮发现的问题变成下一轮的「已排除方案」 |
| `dossier.py` | `validate` 校验格式和引用、`check` 跑验收、`scope` 查越界改动、`packet` 打包给不能读文件的执行方、`render` 生成人看的视图 |
| `image_diff.py` | 截图与参考图按区域对比，带容差和屏蔽区，用于「看起来要和 X 一样」的验收 |

执行方**不需要装任何东西**：每个 dossier 里都带一份 `EXECUTOR.md`（执行方契约）和 `bin/dossier.py`，给它一句「读 `.plan-dossier/EXECUTOR.md`，做 s1」就够了。

## 为什么要它

计划交出去以后通常坏在四个地方：

1. **规划时就没想到**：某个决策被默认了，执行方遇到时只能自己猜。→ **逼问**：把工作画成决策树，一轮轮把「前沿」问题走完，事实自己查，真正属于你的决策一次性问你，带推荐答案。
2. **执行方又走回了老路**：之前试过、出过问题的做法，没有人告诉它。→ **已排除方案**：不只记「别碰哪个文件」，也记「别用哪种做法、上次出了什么事」，并尽量配一个能发现回退的检查。
3. **说做完了，但没法验证**：验收写的是形容词，执行方「自以为」做好了。→ **可执行验收**：每条验收都指向一个检查——命令、要产出的证据（截图/录屏/文件 + 对比命令），或者注明为什么只能人工看。
4. **改了计划外的东西，接回时不知道改了什么**。→ **范围 + 必写交接**：每个任务卡写明能改哪些路径，`scope` 命令直接列出越界文件；每张卡做完必须留四段式交接：产出、检查结果、偏离、状态。

## 什么时候省用量

规划方每做一步都要重读整段对话，所以它的花费大约是「步数 × 对话长度」。plan-relay 想省的是规划方这一侧，实际用下来要满足几个条件才省：

- **任务纵切**：每张卡做完，用户都能直接看到或试到效果。按「底层 → 控制器 → 界面」横着切，前面几张卡看不出任何变化，接回只能逐行读代码，花的跟自己写差不多。
- **验收能自动跑**：检查是命令，执行方自己跑，规划方接回时只跑一遍机械检查、看交接和证据，只在失败、越界、危险路径处读代码。
- **一个阶段一个会话**：规划完就结束，接回开新会话。状态在 dossier 和仓库里，不在聊天记录里。
- **便宜的信息源优先**：查参考产品先看文档、字符串、常量、反编译代码（只搜关键字、读命中附近）；截图录屏只拍一次存进 `refs/`；要操作设备就写成脚本一次跑完，或交给执行方跑。

不满足这些时（任务小、看不到效果、检查只能人工），自己直接做更省。

## 用法

**规划**：对 Claude 说「用 plan-relay 给这件事做计划，交给 Cursor 执行」。它会：

1. 判断用完整版、精简版还是只在回复里写计划（一句话说明，不来回问）。
2. 逼问：查代码、查历史提交和交接日志、实测参考产品；把需要你拍板的决策一次性列出，每条带推荐答案，回「都按推荐」即可。
3. 写 `.plan-dossier/`，跑 `validate` 直到干净，冻结。

**交给执行方**：

```
读 .plan-dossier/EXECUTOR.md，做任务 s1。
```

执行方只能在网页对话框里工作（不能读文件）时，把 `python .plan-dossier/bin/dossier.py packet s1` 的输出贴过去。

**接回**：对 Claude 说「Cursor 做完了，接回来」。`relay-intake` 会冻结现场、跑 `validate` / `check` / `scope`、逐条对照交接和实测结果，给出每张卡的结论：接受、修复或重新规划，并把问题写进下一版的已排除方案。

## 目录

```
.plan-dossier/
  EXECUTOR.md        执行方契约（从 templates/ 复制）
  bin/dossier.py     工具（从 scripts/ 复制）
  plan.yaml          L0 冻结：目标、约束、决策、已排除、检查、任务图、风险、空白
  tasks/NN_*.yaml    L1 冻结：每个任务一张卡，含 touch（可改范围）、验收、stop_if（何时停下）
  ledger.jsonl       L2 只追加：代码在哪、查到的事实和结论（不存源码）
  handoff/NN.md      L3 执行方写：产出、检查、偏离、状态
  refs/              参考证据（参考截图、录屏、样例输出）
  views/             渲染产物，可随时删除重建
```

完整示例见 [examples/csv-export](examples/csv-export/.plan-dossier)。

## 安装

**Claude Code**（插件方式）：

```
/plugin marketplace add open-axio/plan-relay
/plugin install plan-relay@plan-relay
```

**其他支持 skill 的 Agent**（Claude Code 手动、Codex、Cursor 等）：把 `skills/plan-relay` 和 `skills/relay-intake` 复制到对应的 skills 目录，例如 `~/.claude/skills/`。

**claude.ai / Claude 桌面端**：把两个 skill 目录分别打成 zip，在设置的 Skills 里上传。

工具需要 Python 3.8+ 和 `pyyaml`；`image_diff.py` 另需 `pillow`、`numpy`。

## 和来源的区别

本仓库在两个 MIT 项目基础上修改而来，详见 [NOTICE.md](NOTICE.md)：

- **[plan-dossier](https://github.com/Halonnnnn/plan-dossier)**（Halonnnnn）：保留了按「过时方式」分层、只追加的记录、可信度分级、复审隔离、单一信息源。改动：
  - 补上执行方契约，交接从「可选」改为「必写」，并增加「检查结果」一节。
  - 验收必须指向可执行的检查，新增 `evidence` 类检查和图像对比工具。
  - 排除项增加 `approach` 类型和 `detect` 检查。
  - 任务卡增加 `touch` 和 `stop_if`，配 `scope` 命令。
  - 新增接回流程。
  - 规划时要读的规则约 24KB（原版约 31KB，且这里多了逼问和验收写法两部分）；执行方只读约 3KB 的 `EXECUTOR.md`。命令行工具从 Node 改为单文件 Python，随 dossier 一起复制。
- **[grilling](https://github.com/mattpocock/skills)**（Matt Pocock，`grill-me` 背后的实现）：保留了决策树、按前沿分轮提问、「事实自己查，决策交给人」。改动：
  - 默认由规划方自己做决策，只有花钱、账号、不可逆、偏离目标、无参考的纯审美、改范围这几类才问人，并且一次问完。
  - 无人值守时采用推荐答案，记入待确认问题。
  - 增加「挖掘过往失败」一步，产出已排除方案。

## 测试

```
pip install pyyaml pillow numpy pytest
python -m pytest tests
```

## 许可

MIT，见 [LICENSE](LICENSE)。
