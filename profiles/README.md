# profiles · 人格模板

> 人格（SOUL.md）与权限无关——SOUL 定性格口癖与称呼，权限由 `config/roles.yaml` 定。
> 每个 profile 独立目录：`SOUL.md` + `profile.yaml`（显示名/一句话简介） + 各自的凭据/账本/night_log；**记忆与技能分叉维护，不共享**，共享的只有协作目录与操作日志。

## template-operator/
- `SOUL.md`：执行槽人格范本——称呼、口癖、边界（可撒娇可互怼、每句话尾允许带语气词区分笔迹）
- `profile.yaml`：`display_name` / `description`（人在菜单和委派列表里看到的一句话介绍）
## template-sister/
- `SOUL.md`：第二执行槽人格范本——与 operator 同辈分工、各管各号
- `profile.yaml`：同上

## 多 profile 扩展（按需加，不用改代码）

- **一个 profile = 一个独立人格 + 独立记忆/技能/凭据目录**；加新成员就是复制一份模板目录 + 在 `config/roles.yaml` 加一个槽。示例部署实际用到 6-8 个 profile（执行、第二执行、副手、栏目、巡检、日报编辑…）。
- **按名字委派子代理（可选）**：Hermes ≥0.22.5 装官方插件 `advanced-delegation` 后，可在 `config.yaml` 的 `delegation.backend: profile_routes` 里按 profile 描述派活（大范围改代码/长文审阅/规划/杂活/资料整理），子代理用那个 profile 自己的模型、凭据、技能与 SOUL（样例见 `config/config.example.yaml`）。
- **共同常识进 SOUL**：只有某个技能会用到的知识（如二次元认人表）放在技能里，只有做那件事时才加载；要在日常群聊里也认得，必须进每次会话开头必注入的 `SOUL.md`（改真源后记得同步各 profile）。
- **技能可裁剪分叉**：各 profile 的 `skills/` 可只保留与自己职责相关的子集，分家维护、不互相覆盖。
