import logging
import sys
import argparse
from typing import Dict
from .orchestrator import Orchestrator
from .config import configure_failures, FailureConfig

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


def run_single(goal: str, failure_config: FailureConfig) -> Dict:
    orchestrator = Orchestrator(failure_config)
    result = orchestrator.run(goal)
    return result


def run_self_test(goal: str, seed: int) -> bool:
    logger.info("=" * 60)
    logger.info(f"[自测] 验证固定种子的可复现性")
    logger.info(f"[自测] 目标: {goal}")
    logger.info(f"[自测] 种子: {seed}")
    logger.info("=" * 60)

    logger.info("\n--- 第一次运行 ---")
    configure_failures(seed=seed)
    result1 = run_single(goal, FailureConfig(seed=seed))
    history1 = [(h["task_id"], h["action"], h.get("success")) for h in result1.get("history", [])]

    logger.info("\n--- 第二次运行 ---")
    configure_failures(seed=seed)
    result2 = run_single(goal, FailureConfig(seed=seed))
    history2 = [(h["task_id"], h["action"], h.get("success")) for h in result2.get("history", [])]

    logger.info("\n" + "=" * 60)
    logger.info("[自测] 比较两次运行的执行历史...")
    logger.info("=" * 60)

    logger.info(f"\n第一次执行历史 (共 {len(history1)} 步):")
    for i, (task_id, action, success) in enumerate(history1):
        status = "成功" if success else "失败"
        logger.info(f"  {i+1}. {task_id} - {action} ({status})")

    logger.info(f"\n第二次执行历史 (共 {len(history2)} 步):")
    for i, (task_id, action, success) in enumerate(history2):
        status = "成功" if success else "失败"
        logger.info(f"  {i+1}. {task_id} - {action} ({status})")

    if history1 == history2:
        logger.info("\n✅ 两次运行的执行历史完全一致！可复现性验证通过。")
        return True
    else:
        logger.error("\n❌ 两次运行的执行历史不一致！")
        return False


def main():
    parser = argparse.ArgumentParser(description="多 Agent 协作系统")
    parser.add_argument(
        "goal",
        nargs="*",
        help="执行目标（如：写一封项目进展汇报邮件）",
    )
    parser.add_argument(
        "--demo-failures",
        action="store_true",
        help="开启演示用确定性失败模式（t1, t3 执行失败；t2, t3 审查失败）",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="设置随机种子，开启带种子的随机失败模式（同种子可复现）",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="运行自测：同一目标、固定种子连续跑两次，验证可复现性",
    )
    parser.add_argument(
        "--self-test-goal",
        type=str,
        default="生成一份Q1销售报告",
        help="自测用的目标（默认：生成一份Q1销售报告）",
    )
    parser.add_argument(
        "--self-test-seed",
        type=int,
        default=42,
        help="自测用的随机种子（默认：42）",
    )

    args = parser.parse_args()

    if args.self_test:
        success = run_self_test(args.self_test_goal, args.self_test_seed)
        sys.exit(0 if success else 1)

    if args.goal:
        goal = " ".join(args.goal)
    else:
        import random
        goal = random.choice(DEFAULT_GOALS)
        logger.info(f"未指定目标，随机选择: {goal}")

    configure_failures(
        demo_failures=args.demo_failures,
        seed=args.seed,
    )

    if args.seed is not None:
        logger.info(f"[配置] 随机失败模式，种子: {args.seed}")
    elif args.demo_failures:
        logger.info(f"[配置] 确定性失败模式（t1,t3执行失败；t2,t3审查失败）")
    else:
        logger.info(f"[配置] 默认模式（无失败，一次通过）")

    result = run_single(goal, None)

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
