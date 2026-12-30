# G-缺口裁决与人工闸口

末端呈现逐条ID、类型、锚点、三档与最近邻逐项差异、四维理由、MVR、贡献类型与高度档位，并补第六段一句话“填了它会改变什么”，保留伪空白复核入口。高度评估是 AI 预判、只呈现不裁决。请用户抽查2–3锚点及1–2核验判定，再逐条同意/推翻/修正+理由。AI原文抽查不冒充用户已做。
只有真实用户明确覆盖各条目的裁决才能approved/定稿。部分裁决保留未决；“继续”、AI自审、CLI检查通过均不能替代。证据改动需复核受影响裁决，记录真实原话、时间、范围、ID和绑定哈希，不覆盖历史。
用户对完整呈现的集中稿明确“整体接受”时，可关联到其明确覆盖的全部ID。必须保存该稿快照、哈希、逐项理由及确认范围；注明理由来自采纳已呈现文本，不编造逐项另写原话或亲自核查经历。执行委托、含糊认可与完整版本的明确接受分开记录。
`20-gaps.md` 未决版可先写，标题标待裁决；裁决后与幸存清单一起定稿，交W5。规模不足与未完成真实OpenCode模型试跑等验收问题不能因研究批准而隐藏。

## 操作者的离线脚本

scribe只用edit/write/patch，shell全deny；下列命令供项目操作者执行，不是角色权限例外。项目根目录下：

```powershell
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis complete --stage extraction
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis complete --stage verification
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis complete --stage reconnaissance
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis check --stage gap
```

最后一条在无裁决时必须失败。完成阶段会检查文件存在并记录哈希，修改早期证据后下游检查失效。
真实裁决取得后，将逐条记录保存JSON文件（数组，每项 `gap_id`、`decision`=agree/overturn/revise、`reason`、`user_text`，覆盖registry全部ID，不遗漏淘汰复核项），再运行：

```powershell
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis decide --decision approve --user-text "真实用户原话" --scope "真实裁决适用范围" --decisions-file path/to/real-decisions.json
```

脚本只校验记录与哈希，无法验证人类身份或原话真实性；严禁AI编造原话喂给脚本。批准绑定三阶段产物、20-gaps.md及裁决JSON快照；改动使闸口失效。修订请求可用 `--decision revise`，不是批准。
