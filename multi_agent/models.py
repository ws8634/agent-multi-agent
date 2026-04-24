from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Any, Optional


class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class MessageType(Enum):
    PLAN_REQUEST = "plan_request"
    PLAN_RESPONSE = "plan_response"
    EXECUTE_REQUEST = "execute_request"
    EXECUTE_RESPONSE = "execute_response"
    REVIEW_REQUEST = "review_request"
    REVIEW_RESPONSE = "review_response"
    REPLAN_REQUEST = "replan_request"


@dataclass
class SubTask:
    task_id: str
    description: str
    dependencies: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    output: Optional[Any] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskGraph:
    tasks: Dict[str, SubTask] = field(default_factory=dict)
    goal: str = ""

    def add_task(self, task: SubTask) -> None:
        self.tasks[task.task_id] = task

    def get_ready_tasks(self) -> List[SubTask]:
        ready = []
        for task in self.tasks.values():
            if task.status == TaskStatus.PENDING:
                deps_satisfied = all(
                    self.tasks.get(dep_id, None) and 
                    self.tasks[dep_id].status == TaskStatus.COMPLETED
                    for dep_id in task.dependencies
                )
                if deps_satisfied:
                    ready.append(task)
        return ready

    def is_complete(self) -> bool:
        return all(
            task.status == TaskStatus.COMPLETED 
            for task in self.tasks.values()
        )

    def get_task(self, task_id: str) -> Optional[SubTask]:
        return self.tasks.get(task_id)


@dataclass
class Message:
    msg_type: MessageType
    source: str
    target: str
    payload: Dict[str, Any]
    correlation_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "msg_type": self.msg_type.value,
            "source": self.source,
            "target": self.target,
            "payload": self.payload,
            "correlation_id": self.correlation_id,
        }
