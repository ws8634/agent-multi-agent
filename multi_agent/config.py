import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, Optional, List


class FailureMode(Enum):
    DETERMINISTIC = "deterministic"
    RANDOM = "random"


@dataclass
class FailureConfig:
    mode: FailureMode = FailureMode.DETERMINISTIC
    seed: Optional[int] = None
    _rng: random.Random = field(default_factory=lambda: random.Random())
    _deterministic_exec_fail_tasks: List[str] = field(default_factory=lambda: ["t1", "t3"])
    _deterministic_review_fail_tasks: List[str] = field(default_factory=lambda: ["t2", "t3"])
    _initialized: bool = False

    def __post_init__(self):
        if self.seed is not None:
            self._rng = random.Random(self.seed)
            self.mode = FailureMode.RANDOM
        self._initialized = True

    def should_executor_fail(
        self,
        task_id: str,
        retry_count: int,
        description: str = "",
    ) -> bool:
        if retry_count > 0:
            return False

        if self.mode == FailureMode.DETERMINISTIC:
            return task_id in self._deterministic_exec_fail_tasks

        else:
            return self._rng.random() < 0.3

    def should_reviewer_fail(
        self,
        task_id: str,
        retry_count: int,
        description: str = "",
    ) -> bool:
        if retry_count > 0:
            return False

        if self.mode == FailureMode.DETERMINISTIC:
            return task_id in self._deterministic_review_fail_tasks

        else:
            return self._rng.random() < 0.25

    def get_executor_failure_reason(self, task_id: str) -> str:
        reasons = [
            "执行过程中遇到未预期的错误，需要重新执行",
            "输出格式不符合预期规范，需要调整",
            "依赖数据引用有误，需要检查并重新执行",
        ]
        if self.mode == FailureMode.RANDOM:
            return self._rng.choice(reasons)
        else:
            idx = hash(task_id) % len(reasons)
            return reasons[idx]

    def get_reviewer_failure_reason(self, task_id: str) -> str:
        reasons = [
            "产出内容不够完整，缺少关键信息",
            "格式不符合预期规范，需要调整",
            "与依赖任务的产出存在不一致",
            "没有完全满足任务描述的所有要求",
        ]
        if self.mode == FailureMode.RANDOM:
            return self._rng.choice(reasons)
        else:
            idx = hash(task_id + "_review") % len(reasons)
            return reasons[idx]

    def is_demo_mode(self) -> bool:
        return self.mode == FailureMode.RANDOM or len(self._deterministic_exec_fail_tasks) > 0 or len(self._deterministic_review_fail_tasks) > 0


GLOBAL_FAILURE_CONFIG: FailureConfig = FailureConfig()


def configure_failures(
    demo_failures: bool = False,
    seed: Optional[int] = None,
) -> FailureConfig:
    global GLOBAL_FAILURE_CONFIG

    if seed is not None:
        GLOBAL_FAILURE_CONFIG = FailureConfig(
            mode=FailureMode.RANDOM,
            seed=seed,
        )
    elif demo_failures:
        GLOBAL_FAILURE_CONFIG = FailureConfig(
            mode=FailureMode.DETERMINISTIC,
        )
    else:
        GLOBAL_FAILURE_CONFIG = FailureConfig(
            mode=FailureMode.DETERMINISTIC,
            _deterministic_exec_fail_tasks=[],
            _deterministic_review_fail_tasks=[],
        )

    return GLOBAL_FAILURE_CONFIG


def get_failure_config() -> FailureConfig:
    return GLOBAL_FAILURE_CONFIG
