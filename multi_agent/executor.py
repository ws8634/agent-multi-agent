import logging
import time
import random
from typing import Dict, Any, List
from .models import (
    SubTask, TaskGraph, TaskStatus, Message, MessageType
)

logger = logging.getLogger(__name__)


class Executor:
    AGENT_NAME = "executor"

    def __init__(self):
        self.execution_count = 0
        self._failure_pattern: Dict[str, int] = {}

    def handle_message(self, msg: Message) -> Message:
        logger.info(f"[Executor] 收到消息: {msg.msg_type.value}")

        if msg.msg_type == MessageType.EXECUTE_REQUEST:
            return self._execute(msg)
        else:
            raise ValueError(f"Executor 不支持消息类型: {msg.msg_type}")

    def _execute(self, msg: Message) -> Message:
        task_graph = msg.payload.get("task_graph")
        task_id = msg.payload.get("task_id")
        dependency_outputs = msg.payload.get("dependency_outputs", {})

        if not task_graph or not task_id:
            return Message(
                msg_type=MessageType.EXECUTE_RESPONSE,
                source=self.AGENT_NAME,
                target=msg.source,
                payload={
                    "success": False,
                    "error": "缺少 task_graph 或 task_id",
                },
                correlation_id=msg.correlation_id,
            )

        task = task_graph.get_task(task_id)
        if not task:
            return Message(
                msg_type=MessageType.EXECUTE_RESPONSE,
                source=self.AGENT_NAME,
                target=msg.source,
                payload={
                    "success": False,
                    "error": f"任务 {task_id} 不存在",
                },
                correlation_id=msg.correlation_id,
            )

        logger.info(f"[Executor] 开始执行任务: {task_id} - {task.description}")
        
        if dependency_outputs:
            logger.info(f"[Executor] 依赖产出: {list(dependency_outputs.keys())}")

        task.status = TaskStatus.IN_PROGRESS

        output = self._simulate_execution(task, dependency_outputs)
        
        self.execution_count += 1

        if output.get("success", False):
            task.output = output.get("result")
            task.status = TaskStatus.NEEDS_REVIEW
            logger.info(f"[Executor] 任务 {task_id} 执行完成，等待审查")
        else:
            task.output = output.get("error")
            task.status = TaskStatus.FAILED
            logger.warning(f"[Executor] 任务 {task_id} 执行失败: {output.get('error')}")

        return Message(
            msg_type=MessageType.EXECUTE_RESPONSE,
            source=self.AGENT_NAME,
            target=msg.source,
            payload={
                "success": task.status == TaskStatus.NEEDS_REVIEW,
                "task_id": task_id,
                "task_status": task.status.value,
                "task_output": task.output,
            },
            correlation_id=msg.correlation_id,
        )

    def _simulate_execution(self, task: SubTask, dependency_outputs: Dict[str, Any]) -> Dict[str, Any]:
        retry_count = task.metadata.get("retry_count", 0)
        desc_lower = task.description.lower()

        if retry_count == 0:
            if task.task_id in self._failure_pattern:
                pass
            else:
                self._failure_pattern[task.task_id] = random.randint(0, 1)

            if self._failure_pattern.get(task.task_id, 0) == 0:
                pass
            else:
                if random.random() < 0.3:
                    logger.info(f"[Executor] 模拟第一次执行失败（用于测试重试流程）")
                    return {
                        "success": False,
                        "error": self._generate_failure_reason(desc_lower)
                    }

        time.sleep(0.5)

        result = self._generate_mock_output(task, dependency_outputs)

        return {
            "success": True,
            "result": result
        }

    def _generate_failure_reason(self, desc_lower: str) -> str:
        reasons = [
            "执行过程中遇到未预期的错误，需要重新执行",
            "输出格式不符合预期规范，需要调整",
            "依赖数据引用有误，需要检查并重新执行",
        ]
        return random.choice(reasons)

    def _generate_mock_output(self, task: SubTask, dependency_outputs: Dict[str, Any]) -> Any:
        task_id = task.task_id
        desc = task.description

        if "收件人" in desc or "主题" in desc:
            return {
                "recipients": ["user@example.com", "admin@example.com"],
                "subject": "关于项目进展的汇报",
            }
        elif "撰写报告" in desc or "报告正文" in desc:
            return {
                "report_content": """# Q1季度销售报告

## 执行摘要
本季度销售业绩表现良好，总销售额达到150,000元，同比增长15%。

## 详细分析
1. **月度趋势**：从1月到3月，销售额持续增长，3月达到峰值60,000元。
2. **产品表现**：产品B是主要收入来源，占总销售额的60%。

## 建议
1. 继续加大产品B的市场推广
2. 分析产品A的增长瓶颈

## 结论
Q1季度超额完成销售目标，为全年目标奠定了良好基础。"""
            }
        elif "邮件正文" in desc or ("正文" in desc and "邮件" in desc):
            return {
                "content": """尊敬的收件人：

您好！这是一封关于项目进展的汇报邮件。

截至目前，项目进展顺利，各模块均按计划推进。
预计下周可以完成第一阶段的开发工作。

如有任何问题，请随时与我联系。

此致
敬礼""",
            }
        elif "附件" in desc:
            return {
                "attachments": [
                    {"name": "项目进展报告.pdf", "size": "2.5MB"},
                    {"name": "数据图表.xlsx", "size": "1.2MB"},
                ]
            }
        elif "发送" in desc or "确认" in desc:
            return {
                "send_status": "success",
                "send_time": "2026-04-24 10:00:00",
                "message_id": "msg_1234567890",
            }

        elif "数据" in desc and ("提取" in desc or "连接" in desc):
            return {
                "raw_data": [
                    {"id": 1, "name": "产品A", "sales": 1000, "date": "2026-01"},
                    {"id": 2, "name": "产品B", "sales": 1500, "date": "2026-01"},
                    {"id": 3, "name": "产品A", "sales": 1200, "date": "2026-02"},
                    {"id": 4, "name": "产品B", "sales": 1800, "date": "2026-02"},
                ]
            }
        elif "清洗" in desc or "预处理" in desc:
            return {
                "cleaned_data": [
                    {"id": 1, "name": "产品A", "sales": 1000, "month": "2026-01"},
                    {"id": 2, "name": "产品B", "sales": 1500, "month": "2026-01"},
                    {"id": 3, "name": "产品A", "sales": 1200, "month": "2026-02"},
                    {"id": 4, "name": "产品B", "sales": 1800, "month": "2026-02"},
                ],
                "stats": {"total_records": 4, "null_count": 0}
            }
        elif "转换" in desc or "计算" in desc:
            return {
                "transformed_data": {
                    "summary": {
                        "total_sales": 5500,
                        "avg_sales_per_month": 2750,
                        "product_a_total": 2200,
                        "product_b_total": 3300,
                    },
                    "monthly_comparison": {
                        "2026-01": {"total": 2500, "growth": None},
                        "2026-02": {"total": 3000, "growth": 0.2},
                    }
                }
            }
        elif "验证" in desc:
            return {
                "validation_result": "passed",
                "checks": [
                    {"name": "数据完整性", "status": "passed"},
                    {"name": "计算准确性", "status": "passed"},
                    {"name": "格式一致性", "status": "passed"},
                ]
            }

        elif "收集" in desc and "报告" in desc:
            return {
                "report_data": {
                    "title": "Q1季度销售报告",
                    "period": "2026年1月 - 2026年3月",
                    "key_metrics": {
                        "总销售额": "150,000元",
                        "同比增长": "+15%",
                        "客户数量": 1200,
                    }
                }
            }
        elif "分析" in desc and "图表" in desc:
            return {
                "charts": [
                    {
                        "type": "line_chart",
                        "title": "月度销售额趋势",
                        "data_points": {"1月": 40000, "2月": 50000, "3月": 60000},
                    },
                    {
                        "type": "bar_chart",
                        "title": "产品销售对比",
                        "data_points": {"产品A": 60000, "产品B": 90000},
                    },
                ],
                "insights": [
                    "销售额呈逐月上升趋势",
                    "产品B贡献了主要销售额",
                ]
            }
        elif "排版" in desc or "最终报告" in desc:
            return {
                "final_report": {
                    "filename": "Q1季度销售报告_最终版.pdf",
                    "page_count": 12,
                    "sections": ["封面", "目录", "执行摘要", "详细分析", "图表", "建议", "附录"],
                    "status": "ready_for_distribution",
                }
            }

        elif "理解" in desc or "分析目标" in desc:
            return {
                "understanding": f"已理解目标：{task.description}",
                "key_objectives": ["明确目标范围", "识别关键约束条件", "确定成功标准"],
            }
        elif "计划" in desc or "策略" in desc:
            return {
                "plan": {
                    "approach": "分阶段执行策略",
                    "phases": ["准备阶段", "执行阶段", "验证阶段"],
                    "estimated_duration": "预计需要3个步骤",
                }
            }
        elif "核心操作" in desc:
            return {
                "execution_result": {
                    "status": "completed",
                    "output": f"已完成核心操作：{task.description}",
                    "artifacts_generated": ["中间结果1", "中间结果2"],
                }
            }
        elif "验证" in desc or "总结" in desc:
            return {
                "verification": {
                    "success": True,
                    "summary": f"目标已完成：{task.description}",
                    "lessons_learned": ["按计划执行效果良好", "需要注意细节处理"],
                }
            }

        return {
            "generic_output": f"已完成任务: {task.description}",
            "task_id": task_id,
            "timestamp": "2026-04-24 10:00:00",
        }
