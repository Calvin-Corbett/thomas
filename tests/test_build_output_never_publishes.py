"""A local install's build/ folder never reaches a public release.

A non-editable `pip install .` inside the checkout writes build/lib/, a copy of every package file. A private file
copied there (build/lib/thomas/security/secret_canaries.py) has a different path from the one the exclude list names,
so only a rule for the folder itself keeps the copy out.
"""

from __future__ import annotations

from pathlib import Path

from scripts.forge.publish.public_tree import public_rules, split_paths

ROOT = Path(__file__).resolve().parents[1]


def test_build_and_dist_output_is_left_out_of_the_public_tree() -> None:
    paths = [
        "README.md",
        "build/lib/thomas/security/secret_canaries.py",
        "build/lib/thomas/__init__.py",
        "dist/thomas_ai-0.19.52-py3-none-any.whl",
    ]
    kept, removed = split_paths(paths, public_rules(ROOT, paths))
    assert kept == ["README.md"]
    assert set(removed) == set(paths[1:])
