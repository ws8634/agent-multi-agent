import logging
import uuid
from typing import Dict, Any, List, Optional
from .models import (
    TaskGraph, TaskStatus, Message, MessageType
)
from .planner import Planner
from .executor import Executor
from .reviewer import Reviewer
from .config import FailureConfig, get_failure_config

logger = logging.getLogger(__name__)


class MessageBus:
    def __init__(self):
        self._agents: Dict[str, Any] = {}

    def register_agent(self, agent_name: str, agent_instance: Any) -> None:
        self._agents[agent_name] = agent_instance
        logger.info(f"[MessageBus] 注册 Agent: {agent_name}")

    def send_and_receive(self, msg: Message) -> Optional[Message]:
        if msg.target not in self._agents:
            raise ValueError(f"目标 Agent 不存在: {msg.target}")
        
        logger.debug(f"[MessageBus] 发送消息: {msg.msg_type.value} 从 {msg.source} 到 {msg.target}")
        
        agent = self._agents[msg.target]
        response = agent.handle_message(msg)
        
        logger.debug(f"[MessageBus] 收到响应: {response.msg_type.value} 从 {msg.target}")
        return response


class Orchestrator:
    ORCHESTRATOR_NAME = "orchestrator"
    MAX_RETRIES = 3

    def __init__(self, failure_config: FailureConfig = None):
        self._failure_config = failure_config or get_failure_config()
        
        self.message_bus = MessageBus()
        self.planner = Planner()
        self.executor = Executor(self._failure_config)
        self.reviewer = Reviewer(self._failure_config)

        self.message_bus.register_agent(Planner.AGENT_NAME, self.planner)
        self.message_bus.register_agent(Executor.AGENT_NAME, self.executor)
        self.message_bus.register_agent(Reviewer.AGENT_NAME, self.reviewer)

        self.current_task_graph: Optional[TaskGraph] = None
        self.execution_history: List[Dict[str, Any]] = []

    def run(self, goal: str) -> Dict[str, Any]:
        logger.info(f"\n{'='*60}")
        logger.info(f"[Orchestrator] 开始执行目标: {goal}")
        logger.info(f"{'='*60}\n")

        correlation_id = str(uuid.uuid4())[:8]

        logger.info("[步骤 1] 请求 Planner 进行任务规划...")
        plan_response = self._request_plan(goal, correlation_id)

        if not plan_response or not plan_response.payload.get("task_graph"):
            return {
                "success": False,
                "error": "规划失败",
                "goal": goal,
            }

        self.current_task_graph = plan_response.payload["task_graph"]
        plan_id = plan_response.payload.get("plan_id", "unknown")
        logger.info(f"[Orchestrator] 收到规划结果 (plan_id: {plan_id})")
        self._log_task_graph_status()

        logger.info("\n[步骤 2] 开始执行任务图...")
        success = self._execute_task_graph(correlation_id)

        logger.info(f"\n{'='*60}")
        if success:
            logger.info("[Orchestrator] 所有任务执行完成！")
        else:
            logger.error("[Orchestrator] 任务执行失败！")
        logger.info(f"{'='*60}\n")

        return {
            "success": success,
            "goal": goal,
            "plan_id": plan_id,
            "task_graph": self.current_task_graph,
            "history": self.execution_history,
        }

    def _request_plan(self, goal: str, correlation_id: str) -> Optional[Message]:
        request = Message(
            msg_type=MessageType.PLAN_REQUEST,
            source=self.ORCHESTRATOR_NAME,
            target=Planner.AGENT_NAME,
            payload={"goal": goal},
            correlation_id=correlation_id,
        )
        return self.message_bus.send_and_receive(request)

    def _request_replan(self, task_graph: TaskGraph, failed_task_id: str, feedback: str, correlation_id: str) -> Optional[Message]:
        request = Message(
            msg_type=MessageType.REPLAN_REQUEST,
            source=self.ORCHESTRATOR_NAME,
            target=Planner.AGENT_NAME,
            payload={
                "task_graph": task_graph,
                "failed_task_id": failed_task_id,
                "feedback": feedback,
            },
            correlation_id=correlation_id,
        )
        return self.message_bus.send_and_receive(request)

    def _request_execute(self, task_graph: TaskGraph, task_id: str, dependency_outputs: Dict[str, Any], correlation_id: str) -> Optional[Message]:
        request = Message(
            msg_type=MessageType.EXECUTE_REQUEST,
            source=self.ORCHESTRATOR_NAME,
            target=Executor.AGENT_NAME,
            payload={
                "task_graph": task_graph,
                "task_id": task_id,
                "dependency_outputs": dependency_outputs,
            },
            correlation_id=correlation_id,
        )
        return self.message_bus.send_and_receive(request)

    def _request_review(self, task_graph: TaskGraph, task_id: str, dependency_outputs: Dict[str, Any], correlation_id: str) -> Optional[Message]:
        request = Message(
            msg_type=MessageType.REVIEW_REQUEST,
            source=self.ORCHESTRATOR_NAME,
            target=Reviewer.AGENT_NAME,
            payload={
                "task_graph": task_graph,
                "task_id": task_id,
                "dependency_outputs": dependency_outputs,
            },
            correlation_id=correlation_id,
        )
        return self.message_bus.send_and_receive(request)

    def _execute_task_graph(self, correlation_id: str) -> bool:
        if not self.current_task_graph:
            return False

        while not self.current_task_graph.is_complete():
            ready_tasks = self.current_task_graph.get_ready_tasks()

            if not ready_tasks:
                pending = [t for t in self.current_task_graph.tasks.values() if t.status != TaskStatus.COMPLETED]
                if pending:
                    logger.error(f"[Orchestrator] 存在卡住的任务: {[t.task_id for t in pending]}")
                return False

            for task in ready_tasks:
                logger.info(f"\n--- 处理任务: {task.task_id} ---")

                retry_count = task.metadata.get("retry_count", 0)
                if retry_count > 0:
                    logger.info(f"[Orchestrator] 这是任务 {task.task_id} 的第 {retry_count + 1} 次尝试")

                dependency_outputs = self._get_dependency_outputs(task)

                execute_response = self._request_execute(
                    self.current_task_graph,
                    task.task_id,
                    dependency_outputs,
                    correlation_id,
                )

                if not execute_response or not execute_response.payload.get("success"):
                    logger.warning(f"[Orchestrator] 任务 {task.task_id} 执行失败")
                    retry_result = self._handle_failure(
                        task.task_id,
                        execute_response.payload.get("error", "执行失败") if execute_response else "执行失败",
                        correlation_id,
                    )
                    if not retry_result:
                        return False
                    continue

                self._record_history({
                    "task_id": task.task_id,
                    "action": "execute",
                    "success": True,
                    "output": task.output,
                })

                logger.info(f"[Orchestrator] 任务 {task.task_id} 执行完成，请求审查...")

                review_response = self._request_review(
                    self.current_task_graph,
                    task.task_id,
                    dependency_outputs,
                    correlation_id,
                )

                if not review_response:
                    return False

                review_passed = review_response.payload.get("passed", False)
                review_feedback = review_response.payload.get("feedback", "")

                self._record_history({
                    "task_id": task.task_id,
                    "action": "review",
                    "success": review_passed,
                    "feedback": review_feedback,
                })

                if review_passed:
                    logger.info(f"[Orchestrator] 任务 {task.task_id} 审查通过！")
                else:
                    logger.warning(f"[Orchestrator] 任务 {task.task_id} 审查未通过: {review_feedback}")
                    retry_result = self._handle_failure(
                        task.task_id,
                        review_feedback,
                        correlation_id,
                    )
                    if not retry_result:
                        return False

            self._log_task_graph_status()

        return True

    def _get_dependency_outputs(self, task) -> Dict[str, Any]:
        outputs = {}
        for dep_id in task.dependencies:
            dep_task = self.current_task_graph.get_task(dep_id)
            if dep_task and dep_task.output:
                outputs[dep_id] = dep_task.output
        return outputs

    def _handle_failure(self, task_id: str, feedback: str, correlation_id: str) -> bool:
        task = self.current_task_graph.get_task(task_id)
        if not task:
            return False

        retry_count = task.metadata.get("retry_count", 0)

        if retry_count >= self.MAX_RETRIES:
            logger.error(f"[Orchestrator] 任务 {task_id} 已达到最大重试次数 ({self.MAX_RETRIES})，放弃")
            return False

        logger.info(f"[Orchestrator] 请求 Planner 重新规划（重试次数: {retry_count + 1}/{self.MAX_RETRIES}）")

        replan_response = self._request_replan(
            self.current_task_graph,
            task_id,
            feedback,
            correlation_id,
        )

        if not replan_response:
            return False

        self._record_history({
            "task_id": task_id,
            "action": "replan",
            "success": True,
            "retry_count": retry_count + 1,
        })

        return True

    def _record_history(self, entry: Dict[str, Any]) -> None:
        self.execution_history.append(entry)

    def _log_task_graph_status(self) -> None:
        if not self.current_task_graph:
            return

        logger.info("\n[任务图状态]")
        for task_id, task in self.current_task_graph.tasks.items():
            status_icon = {
                TaskStatus.PENDING: "⏳",
                TaskStatus.IN_PROGRESS: "🔄",
                TaskStatus.NEEDS_REVIEW: "📋",
                TaskStatus.COMPLETED: "✅",
                TaskStatus.FAILED: "❌",
            }.get(task.status, "?")

            logger.info(f"  {status_icon} {task_id}: {task.description} [{task.status.value}]")
        logger.info("")
