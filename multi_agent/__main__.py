import logging
import sys
from .orchestrator import Orchestrator

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    stream=sys.stdout,
)

logger = logging.getLogger(__name__)


DEFAULT_GOALS = [
    "写一封项目进展汇报邮件",
    "生成一份Q1销售报告",
    "处理并分析销售数据",
]


def main():
    if len(sys.argv) > 1:
        goal = " ".join(sys.argv[1:])
    else:
        import random
        goal = random.choice(DEFAULT_GOALS)
        logger.info(f"未指定目标，随机选择: {goal}")

    orchestrator = Orchestrator()
    result = orchestrator.run(goal)

    if result["success"]:
        logger.info("\n" + "=" * 60)
        logger.info("最终结果: 成功!")
        logger.info(f"目标: {result['goal']}")
        logger.info(f"规划ID: {result['plan_id']}")

        task_graph = result["task_graph"]
        if task_graph:
            logger.info("\n任务产出汇总:")
            for task_id, task in task_graph.tasks.items():
                logger.info(f"\n  [{task_id}] {task.description}")
                if task.output:
                    output_preview = str(task.output)
                    if len(output_preview) > 200:
                        output_preview = output_preview[:200] + "..."
                    logger.info(f"      产出: {output_preview}")

        logger.info("=" * 60)
        sys.exit(0)
    else:
        logger.error("\n" + "=" * 60)
        logger.error("最终结果: 失败!")
        logger.error(f"目标: {result['goal']}")
        logger.error(f"错误: {result.get('error', '未知错误')}")
        logger.error("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    main()
