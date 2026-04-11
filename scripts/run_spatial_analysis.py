"""
SpatialExplorer Phase D driver script.

Usage:
    python scripts/run_spatial_analysis.py \
        --h5ad data/spatial/test_lymph_node.h5ad \
        --paper data/spatial/test_lymph_node_summary.txt \
        --name lymph_node_test \
        --num-analyses 1 \
        --max-iterations 3 \
        --execution-mode claude
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# 加载 .env.local
root = Path(__file__).resolve().parent.parent
load_dotenv(root / ".env.local", override=True)

# AUTH_TOKEN -> API_KEY 映射（claude_agent_sdk 需要 ANTHROPIC_API_KEY）
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]

# 确保 vendored/ 和 src/ 在 path 上
vendored_dir = root / "vendored"
if vendored_dir.is_dir() and str(vendored_dir) not in sys.path:
    sys.path.insert(0, str(vendored_dir))

src_dir = root / "src"
if src_dir.is_dir() and str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))


def main():
    parser = argparse.ArgumentParser(description="Run SpatialExplorer analysis")
    parser.add_argument("--h5ad", required=True, help="Path to .h5ad file")
    parser.add_argument("--paper", default="", help="Path to paper summary text file")
    parser.add_argument("--name", default="spatial_test", help="Analysis name")
    parser.add_argument("--num-analyses", type=int, default=1, help="Number of analyses")
    parser.add_argument("--max-iterations", type=int, default=4, help="Max steps per analysis")
    parser.add_argument("--max-turns", type=int, default=40, help="Max Claude turns (claude mode)")
    parser.add_argument("--output-dir", default=None, help="Output directory")
    parser.add_argument("--execution-mode", choices=["legacy", "claude"], default="claude")
    parser.add_argument("--no-vlm", action="store_true", help="Disable VLM")
    parser.add_argument("--no-deepresearch", action="store_true", help="Disable DeepResearch")
    args = parser.parse_args()

    # paper_summary_path 不能为空字符串（AnalysisAgentV2.__init__ 做 open().read()）
    # 如果没有提供 paper，创建一个临时的空摘要文件
    paper_path = args.paper
    if not paper_path:
        import tempfile
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
        tmp.write("No paper summary provided. Analyze the spatial transcriptomics dataset independently.")
        tmp.close()
        paper_path = tmp.name

    from spatial_explorer import SpatialAnalysisAgent

    kwargs = dict(
        h5ad_path=os.path.abspath(args.h5ad).replace("\\", "/"),
        paper_summary_path=os.path.abspath(paper_path).replace("\\", "/"),
        model_name=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
        analysis_name=args.name,
        num_analyses=args.num_analyses,
        max_iterations=args.max_iterations,
        execution_mode=args.execution_mode,
        use_VLM=not args.no_vlm,
        use_deepresearch_background=not args.no_deepresearch,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
        openai_api_key=os.getenv("ANTHROPIC_API_KEY"),  # legacy mode uses openai client
    )
    if args.output_dir:
        kwargs["output_dir"] = os.path.abspath(args.output_dir).replace("\\", "/")
    if args.execution_mode == "claude":
        kwargs["max_turns"] = args.max_turns

    print(f"Starting SpatialExplorer ({args.execution_mode} mode)")
    print(f"  h5ad: {kwargs['h5ad_path']}")
    print(f"  model: {kwargs['model_name']}")
    print(f"  analyses: {args.num_analyses}, iterations: {args.max_iterations}")

    agent = SpatialAnalysisAgent(**kwargs)
    agent.run()
    print(f"\n✅ Analysis complete. Outputs: {agent.output_dir}")


if __name__ == "__main__":
    main()
