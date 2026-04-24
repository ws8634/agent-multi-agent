# 多 Agent 协作系统

一个最小化的多 Agent 协作实现，包含三个核心角色：Planner、Executor、Reviewer。

## 运行方式

```bash
python -m multi_agent "写一封项目进展汇报邮件"
```

或

```bash
python -m multi_agent "生成一份Q1销售报告"
```

或

```bash
python -m multi_agent "处理并分析销售数据"
```

## 角色职责

- **Planner（规划者）**: 接收用户目标，拆分为有序子任务并标注依赖关系。支持重规划。
- **Executor（执行者）**: 按依赖顺序执行子任务，返回结构化结果（使用函数桩模拟）。
- **Reviewer（审查者）**: 检查执行结果是否满足任务描述、与依赖是否一致。不通过则触发重试。

## 主要流程

1. 输入目标 → 2. Planner 规划任务图 → 3. Executor 按序执行 → 4. Reviewer 审查
   - 审查通过 → 标记完成
   - 审查不通过 → Planner 重规划 → 再次执行/审查（最多重试3次）
