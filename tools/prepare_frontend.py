"""Prepare the portable frontend bundle for inclusion in a separate Quarto blog."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--frontend-dir",
        default="frontend/heat-stress-watch",
        help="Path to the frontend bundle directory.",
    )
    parser.add_argument(
        "--api-base-url",
        default="",
        help="Public base URL for the deployed backend, for example https://example.onrender.com",
    )
    parser.add_argument(
        "--skip-render",
        action="store_true",
        help="Only update data/api-config.json and do not run `quarto render`.",
    )
    parser.add_argument(
        "--quarto-binary",
        default="quarto",
        help="Quarto executable to use when rendering.",
    )
    return parser.parse_args()


def resolve_frontend_dir(repo_root: Path, frontend_dir: str) -> Path:
    path = Path(frontend_dir)
    if not path.is_absolute():
        path = repo_root / path
    return path


def write_api_config(frontend_dir: Path, api_base_url: str) -> Path:
    config_path = frontend_dir / "data" / "api-config.json"
    payload = {"api_base": api_base_url.rstrip("/")}
    config_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return config_path


def run_quarto_render(repo_root: Path, frontend_dir: Path, quarto_binary: str) -> None:
    target = frontend_dir / "index.qmd"
    subprocess.run([quarto_binary, "render", str(target)], cwd=repo_root, check=True)


def main() -> None:
    args = parse_args()
    repo_root = Path(__file__).resolve().parent.parent
    frontend_dir = resolve_frontend_dir(repo_root, args.frontend_dir)
    config_path = write_api_config(frontend_dir, args.api_base_url)
    print(f"Wrote {config_path.relative_to(repo_root)}")

    if args.skip_render:
        print("Skipped Quarto render.")
        return

    run_quarto_render(repo_root, frontend_dir, args.quarto_binary)
    print(f"Quarto render completed for {frontend_dir.relative_to(repo_root) / 'index.qmd'}.")


if __name__ == "__main__":
    main()
