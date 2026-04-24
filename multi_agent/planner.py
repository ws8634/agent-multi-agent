import logging
from typing import Dict, Any, List
from .models import (
    SubTask, TaskGraph, TaskStatus, Message, MessageType
)

logger = logging.getLogger(__name__)


class Planner:
    AGENT_NAME = "planner"

    def __init__(self):
        self.plan_count = 0

    def handle_message(self, msg: Message) -> Message:
        logger.info(f"[Planner] 收到消息: {msg.msg_type.value}")

        if msg.msg_type == MessageType.PLAN_REQUEST:
            return self._plan(msg)
        elif msg.msg_type == MessageType.REPLAN_REQUEST:
            return self._replan(msg)
        else:
            raise ValueError(f"Planner 不支持消息类型: {msg.msg_type}")

    def _plan(self, msg: Message) -> Message:
        goal = msg.payload.get("goal", "")
        logger.info(f"[Planner] 开始规划目标: {goal}")

        task_graph = self._generate_task_graph(goal)
        self.plan_count += 1

        return Message(
            msg_type=MessageType.PLAN_RESPONSE,
            source=self.AGENT_NAME,
            target=msg.source,
            payload={
                "task_graph": task_graph,
                "plan_id": f"plan_{self.plan_count}"
            },
            correlation_id=msg.correlation_id,
        )

    def _replan(self, msg: Message) -> Message:
        task_graph = msg.payload.get("task_graph")
        failed_task_id = msg.payload.get("failed_task_id")
        feedback = msg.payload.get("feedback", "")

        logger.info(f"[Planner] 收到重规划请求，失败任务: {failed_task_id}")
        logger.info(f"[Planner] 审查反馈: {feedback}")

        if task_graph and failed_task_id:
            task = task_graph.get_task(failed_task_id)
            if task:
                task.status = TaskStatus.PENDING
                task.metadata["retry_count"] = task.metadata.get("retry_count", 0) + 1
                logger.info(f"[Planner] 重置任务 {failed_task_id} 为待执行状态，重试次数: {task.metadata['retry_count']}")

        self.plan_count += 1

        return Message(
            msg_type=MessageType.PLAN_RESPONSE,
            source=self.AGENT_NAME,
            target=msg.source,
            payload={
                "task_graph": task_graph,
                "plan_id": f"plan_{self.plan_count}",
                "is_replan": True,
                "retry_task_id": failed_task_id,
            },
            correlation_id=msg.correlation_id,
        )

    def _generate_task_graph(self, goal: str) -> TaskGraph:
        goal_lower = goal.lower()
        task_graph = TaskGraph(goal=goal)

        if "邮件" in goal_lower or "email" in goal_lower:
            self._add_email_tasks(task_graph)
        elif "报告" in goal_lower or "report" in goal_lower:
            self._add_report_tasks(task_graph)
        elif "数据" in goal_lower or "data" in goal_lower:
            self._add_data_tasks(task_graph)
        else:
            self._add_generic_tasks(task_graph, goal)

        logger.info(f"[Planner] 生成任务图，共 {len(task_graph.tasks)} 个任务")
        for task_id, task in task_graph.tasks.items():
            logger.info(f"  - {task_id}: {task.description}, 依赖: {task.dependencies}")

        return task_graph

    def _add_email_tasks(self, task_graph: TaskGraph) -> None:
        task_graph.add_task(SubTask(
            task_id="t1",
            description="收集收件人信息和邮件主题",
            dependencies=[],
        ))
        task_graph.add_task(SubTask(
            task_id="t2",
            description="撰写邮件正文内容",
            dependencies=["t1"],
        ))
        task_graph.add_task(SubTask(
            task_id="t3",
            description="添加邮件附件（如有需要）",
            dependencies=["t2"],
        ))
        task_graph.add_task(SubTask(
            task_id="t4",
            description="发送邮件并确认发送成功",
            dependencies=["t3"],
        ))

    def _add_report_tasks(self, task_graph: TaskGraph) -> None:
        task_graph.add_task(SubTask(
            task_id="t1",
            description="收集报告所需数据和资料",
            dependencies=[],
        ))
        task_graph.add_task(SubTask(
            task_id="t2",
            description="分析数据并生成图表",
            dependencies=["t1"],
        ))
        task_graph.add_task(SubTask(
            task_id="t3",
            description="撰写报告正文",
            dependencies=["t2"],
        ))
        task_graph.add_task(SubTask(
            task_id="t4",
            description="排版并生成最终报告文档",
            dependencies=["t3"],
        ))

    def _add_data_tasks(self, task_graph: TaskGraph) -> None:
        task_graph.add_task(SubTask(
            task_id="t1",
            description="连接数据源并提取原始数据",
            dependencies=[],
        ))
        task_graph.add_task(SubTask(
            task_id="t2",
            description="清洗和预处理数据",
            dependencies=["t1"],
        ))
        task_graph.add_task(SubTask(
            task_id="t3",
            description="执行数据转换和计算",
            dependencies=["t2"],
        ))
        task_graph.add_task(SubTask(
            task_id="t4",
            description="验证数据完整性和准确性",
            dependencies=["t3"],
        ))

    def _add_generic_tasks(self, task_graph: TaskGraph, goal: str) -> None:
        task_graph.add_task(SubTask(
            task_id="t1",
            description=f"理解并分析目标: {goal}",
            dependencies=[],
        ))
        task_graph.add_task(SubTask(
            task_id="t2",
            description="制定执行计划和策略",
            dependencies=["t1"],
        ))
        task_graph.add_task(SubTask(
            task_id="t3",
            description="执行核心操作",
            dependencies=["t2"],
        ))
        task_graph.add_task(SubTask(
            task_id="t4",
            description="验证执行结果并总结",
            dependencies=["t3"],
        ))
