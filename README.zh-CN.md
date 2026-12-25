<div align="center">

# 🧠 第二大脑 Skill

**让收藏从“存起来”变成“真正学会、随时找回”。**

面向 Dot / Codex / 兼容 Agent 的本地优先知识消化与管理系统。

[English README](README.md) · [MIT 许可](LICENSE) · [Agent Skill](SKILL.md)

</div>

## 🌉 可选：完整个人助手工作流

第二大脑可以与日程、微信和日常对话组成一套可部署、可回归验收的系统，所有连接独立授权，所有状态私有保存。

- **微信自聊**：严格限定本人唯一会话，推荐每天 09:30–23:30 每小时半点检查；公开链接、卡片、实际可读图片以及微信官方跳转确认页的原始链接解析。
- **官方 ClawBot**：可选实时长轮询、持久队列、HMAC HTTPS 唤醒、邮件事件触发与 5 分钟兜底；普通聊天无需强行入库。
- **日程**：单一版本化账本、消息回执去重、独立到时提醒与定期总览；单向投影到 iCloud 专用日历 / Atoll，支持备注回读与自定义日程页的简洁备注预览。
- **工作重心**：授权设备摘要哈希增量同步，结合相关 GPT 项目记忆，滚动维护近期工作进度；离线待补，不猜测。
- **晚报/周报**：研究原文、先检索第二大脑、技术机制和实证边界，按用户选择双私聊发送。

[完整流程与验收清单](references/complete-workflow.md) · [ClawBot 安装与事件触发](references/clawbot.md) · [日程与日历](references/reminders.md)。

仓库包含可复用实现与隔离测试。克隆不等于开启定时任务；必须实际绑定、确认权限、验证触发与回复。事件驱动不保证秒级回复，设备休眠、网络与配额仍有影响。

## 它解决的不是收藏，而是知识管理

- **收集**：支持手动公开链接、论文和文章，或用户自行授权后的微信本人自聊链接收集。
- **消化**：原文优先、分类归档、技术路径/证据/局限逐篇拆解，不把标题当正文。
- **检索**：QMD 本地语义/关键词混合检索，兼顾中英文自然语言查询、主题关联与精确论文名称。
- **巩固**：借鉴 Hindsight，将原始证据提炼为可追溯的观察与动态主题知识。
- **演进与遗忘**：借鉴 Graphiti 记录事实何时有效、何时被获知、何时被新证据替代；热暖冷可逆归档，不自动删除原始资料。
- **反馈**：每日研究晚报逐篇分析；每周研究周报提炼路线判断、主动追踪问题，并提出具体可验证的实验和建议。

```mermaid
flowchart TD
 A["你收藏的公开资料"] --> B["候选队列"]
 B --> C["原文调研、证据分级、分类"]
 C --> D["Markdown 知识库"]
 D --> E["QMD 本地混合检索"]
 D --> F["SQLite 时态事实、巩固观察、生命周期"]
 F --> G["热 / 暖 / 冷 可逆存储层"]
 G --> E
 E --> H["带出处的知识问答"]
 D --> I["每日研究晚报"]
 F --> J["每周研究周报"]
 I --> F
 J --> F
```

## 三层协作

| 层 | 作用 |
| --- | --- |
| QMD 检索层 | 中文多语言向量、关键词、精确命中、状态和主题感知 |
| Hindsight 式巩固层 | 事实、跨来源观察、主题知识，始终引用源证据 |
| Graphiti 式时态/生命周期层 | 双时态历史、事实取代关系、冷热权重、可逆归档 |

Hindsight 和 Graphiti 是**设计参考**，不要求安装两套完整数据库服务。更轻量的实现保留 Markdown 为主库，SQLite 为记忆管理中间层，QMD 为派生索引。

## 快速开始

需要 Python 3.10+（SQLite FTS5/trigram）；使用 QMD 需 Node.js 22+ 和 npm。macOS/Linux 为预期运行环境；Windows 可使用 WSL。

```bash
git clone https://github.com/luke711-xyy/BRAIN-for-LAZY-guys.git second-brain-skill
cd second-brain-skill

export SECOND_BRAIN_HOME="$HOME/.local/share/my-second-brain"
python3 scripts/setup.py

# 可选：安装经过版本固定的本地 QMD 并建立语义索引。
python3 scripts/setup.py --with-qmd
python3 scripts/hybrid_search.py refresh
```

全部个人数据位于 SECOND_BRAIN_HOME，不在 GitHub 仓库内。首次 QMD 刷新下载本地 Qwen3 多语言模型；无 QMD 时可回退 FTS 并明确提示。

### 作为 Skill 配置给 Dot / Codex

将仓库克隆到支持的 Agent Skills 目录（例如 Codex 的 `~/.codex/skills/second-brain-skill`），或请 Agent 阅读 [SKILL.md](SKILL.md) 并执行配置。真实设备、授权、隐私和调度工具依赖各 Agent 的能力，不会硬编码任何人的账户或电脑。

### 添加知识和检索

```bash
python3 scripts/import_candidates.py templates/candidates.example.json
python3 scripts/knowledge.py stats
python3 scripts/hybrid_search.py refresh
python3 scripts/hybrid_search.py search "如何比较触觉反馈与纯视觉控制？" -n 5
```

模板中是虚构示例链接，只用于占位。Agent 会按原文核实情况写入 evidence 状态，不能对未读内容编造总结。

### 微信可选接入

详见 [微信自聊采集配置](references/wechat.md)。这是**可选**的本机只读接入器，仅限用户自己确认的私人自聊。需用户自行决定是否使用独立开源工具 [wx-cli](https://github.com/r266-tech/wx-cli) 并完成其权限初始化；本 Skill 不提取账号密钥，不代填密码，不修改安全设置，不读取其他会话。无法授权就使用手动 public-candidates JSON，无须微信。

### 记忆管理

```bash
python3 scripts/memory_layer.py status
python3 scripts/memory_layer.py maintain --active Research
# 已同意可逆归档策略后，应用经过检查的建议
python3 scripts/memory_layer.py maintain --active Research --apply
```

温度由当前兴趣、有效使用、时间与来源价值影响；保留钉住资料和独有证据，归档只是检索降权或可逆状态调整。真实时态事实有日期、范围、证据ID，旧版本仍可查。完整字段和用法见 [证据与生命周期](references/evidence-lifecycle.md)。检索到旧事实时，还须独立核对同范围的当前有效事实，避免跨设备晚导入的旧记录覆盖真实进度；[时态检索验收](references/evidence-lifecycle.md#updated-facts-retrieval-is-not-decision-correctness)。

## 晚报与周报不是一回事

**晚报**：今天新增读了哪些文章，什么最值得关注？逐篇拆解技术原理、实验结果、限制，以及对当前项目的启示。

**周报**：一周的认识变化、技术路线对比、反例和证据冲突、主动补齐的研究空缺，还有下周最重要的可验证问题。

采用 [晚报任务模板](templates/daily-task.md) 与 [周报任务模板](templates/weekly-task.md)，由用户授权的真实调度工具创建定时任务。默认设置可选择晚间 19:00 和周日 17:00，时区由用户确认，安装不会自动启动任务。

## 测试与边界

```bash
python3 -m unittest discover -s tests -v
```

只用合成测试案例，不包含原用户资料。QMD 的效果与机器、模型和语料有关，建议针对自己的中文、英文、精确、跨主题与历史检索问题做基准测试。

系统可以恢复归档、重建索引和回到来源，但不应把不存在的正文、LLM 推断或未验证的实验结果当作事实。现阶段不包括纯图片 OCR、全文绕过访问限制、微信登录自动化或真实数据永久删除。

欢迎贡献可复现的测试、检索评测和新的安全数据接入器。

独立开源项目，不隶属于 OpenAI、腾讯、QMD、Hindsight 或 Graphiti。

## 首次启动：真正可用的引导

首次调用 Skill 后先询问用户感兴趣的主题、语言、资料来源、存储位置和报告时间，再调研 3–5 篇匹配兴趣的原始资料，填充知识库、实际测试检索并私下发送样例晚报。只有宿主调度器成功创建任务、读回 ID 和下次运行时间后，才标记对应任务启用；不支持定时任务的宿主会明确提示，仍可手动使用。clone 仓库不会自动执行。

- [新手引导与调度验收](references/onboarding.md)；`python3 scripts/onboard.py status` / `doctor` 检查真实进度。
- [配置踩坑与排查](references/troubleshooting.md)；既有库失踪时停止，禁止静默初始化空库。
- [独立备份与恢复](references/backup-recovery.md)：持久私有备份校验 SHA256、还原到新目录，不包含微信凭据或派生索引。恢复后重新核实已登记定时任务。

## 从讨论中沉淀知识

将值得保留的讨论问题、已核实事实、推断、假设及开放问题分开记录。默认讨论草稿不参与普通检索；只有用户实际确认当前版本才能成为共识。修订/撤回保留完整版本历史，检索到的共识不等同于实验证据。详见 [讨论记忆](references/discussion.md)。

## 可选：日程提醒与微信联动

由用户授权真实调度后，使用同一待办账本：每日总览、每两小时提醒所有历史逾期与未来六小时日程，独立到时提醒去重。可以选择每轮必发，无事项则明确提示；完成或取消后才停止相应提醒。微信窗口或额度不足时按用户确认的私聊渠道兜底，不丢失提醒。支持 Apple Calendar 与 Atoll 专用投影及备注同步。详见 [完整工作流](references/complete-workflow.md) 和 [日程规则](references/reminders.md)。
