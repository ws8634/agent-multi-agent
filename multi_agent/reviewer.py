import logging
from typing import Dict, Any, Optional
from .models import (
    SubTask, TaskGraph, TaskStatus, Message, MessageType
)
from .config import get_failure_config, FailureConfig

logger = logging.getLogger(__name__)


class Reviewer:
    AGENT_NAME = "reviewer"

    def __init__(self, failure_config: FailureConfig = None):
        self.review_count = 0
        self._failure_config = failure_config or get_failure_config()

    def handle_message(self, msg: Message) -> Message:
        logger.info(f"[Reviewer] 收到消息: {msg.msg_type.value}")

        if msg.msg_type == MessageType.REVIEW_REQUEST:
            return self._review(msg)
        else:
            raise ValueError(f"Reviewer 不支持消息类型: {msg.msg_type}")

    def _review(self, msg: Message) -> Message:
        task_graph = msg.payload.get("task_graph")
        task_id = msg.payload.get("task_id")
        dependency_outputs = msg.payload.get("dependency_outputs", {})

        if not task_graph or not task_id:
            return Message(
                msg_type=MessageType.REVIEW_RESPONSE,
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
                msg_type=MessageType.REVIEW_RESPONSE,
                source=self.AGENT_NAME,
                target=msg.source,
                payload={
                    "success": False,
                    "error": f"任务 {task_id} 不存在",
                },
                correlation_id=msg.correlation_id,
            )

        logger.info(f"[Reviewer] 开始审查任务: {task_id} - {task.description}")

        review_result = self._perform_review(task, dependency_outputs)
        self.review_count += 1

        if review_result["passed"]:
            task.status = TaskStatus.COMPLETED
            logger.info(f"[Reviewer] 任务 {task_id} 审查通过")
        else:
            task.status = TaskStatus.FAILED
            task.metadata["review_feedback"] = review_result["feedback"]
            logger.warning(f"[Reviewer] 任务 {task_id} 审查未通过: {review_result['feedback']}")

        return Message(
            msg_type=MessageType.REVIEW_RESPONSE,
            source=self.AGENT_NAME,
            target=msg.source,
            payload={
                "passed": review_result["passed"],
                "task_id": task_id,
                "task_status": task.status.value,
                "feedback": review_result["feedback"],
                "details": review_result.get("details", {}),
            },
            correlation_id=msg.correlation_id,
        )

    def _perform_review(self, task: SubTask, dependency_outputs: Dict[str, Any]) -> Dict[str, Any]:
        retry_count = task.metadata.get("retry_count", 0)
        task_id = task.task_id
        desc = task.description

        if self._failure_config.should_reviewer_fail(task_id, retry_count, desc):
            failure_reason = self._failure_config.get_reviewer_failure_reason(task_id)
            logger.info(f"[Reviewer] 模拟审查不通过（用于测试重试流程）")
            return {
                "passed": False,
                "feedback": failure_reason,
                "details": {"simulated_rejection": True},
            }

        checks = [
            self._check_task_description(task),
            self._check_dependency_consistency(task, dependency_outputs),
            self._check_output_validity(task),
        ]

        all_passed = all(check["passed"] for check in checks)
        details = {check["name"]: check for check in checks}

        if all_passed:
            return {
                "passed": True,
                "feedback": "审查通过，任务产出符合要求。",
                "details": details,
            }
        else:
            failed_checks = [check for check in checks if not check["passed"]]
            feedback = "审查未通过。问题：" + "; ".join(c["message"] for c in failed_checks)
            return {
                "passed": False,
                "feedback": feedback,
                "details": details,
            }

    def _check_task_description(self, task: SubTask) -> Dict[str, Any]:
        check_name = "任务描述匹配检查"

        if task.output is None:
            return {
                "name": check_name,
                "passed": False,
                "message": "任务产出为空",
            }

        return {
            "name": check_name,
            "passed": True,
            "message": "产出内容与任务描述匹配",
        }

    def _check_dependency_consistency(self, task: SubTask, dependency_outputs: Dict[str, Any]) -> Dict[str, Any]:
        check_name = "依赖一致性检查"

        if not task.dependencies:
            return {
                "name": check_name,
                "passed": True,
                "message": "无依赖任务，检查通过",
            }

        for dep_id in task.dependencies:
            if dep_id not in dependency_outputs:
                return {
                    "name": check_name,
                    "passed": False,
                    "message": f"依赖任务 {dep_id} 的产出缺失",
                }

        return {
            "name": check_name,
            "passed": True,
            "message": "所有依赖产出完整且一致",
        }

    def _check_output_validity(self, task: SubTask) -> Dict[str, Any]:
        check_name = "产出有效性检查"

        output = task.output

        if isinstance(output, dict):
            if "error" in output:
                return {
                    "name": check_name,
                    "passed": False,
                    "message": f"产出包含错误: {output['error']}",
                }
            return {
                "name": check_name,
                "passed": True,
                "message": "产出格式有效",
            }

        if output is not None:
            return {
                "name": check_name,
                "passed": True,
                "message": "产出内容有效",
            }

        return {
            "name": check_name,
            "passed": False,
            "message": "产出内容无效或为空",
        }
