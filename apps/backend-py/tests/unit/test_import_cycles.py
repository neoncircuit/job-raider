"""
Tests that utility imports do not load the llm package.

Each module is imported in a fresh isolated process. After ``src.utils``
or ``src.utils.logger``, ``src.llm`` must stay unloaded.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

_BACKEND_DIR = Path(__file__).resolve().parents[2]

_FRESH_IMPORTS = (
    "src.utils",
    "src.utils.logger",
    "src.metrics",
    "src.llm.claude_client",
    "src.llm",
    "src.llm.router",
)

_MUST_NOT_LOAD_LLM = (
    "src.utils",
    "src.utils.logger",
)


def _import_in_fresh_process(module: str) -> subprocess.CompletedProcess[str]:
    """
    Import one module with ``python -I`` in a new process.

    Args:
        module: Dotted module name to import.

    Returns:
        Completed process. Stdout contains ``loaded_llm=True`` or
        ``loaded_llm=False``.
    """
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(_BACKEND_DIR)!r})\n"
        f"import {module}\n"
        "print('loaded_llm=' + str('src.llm' in sys.modules))\n"
    )
    return subprocess.run(
        [sys.executable, "-I", "-c", code],
        cwd=_BACKEND_DIR,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


@pytest.mark.parametrize("module", _FRESH_IMPORTS)
def test_fresh_process_import(module: str) -> None:
    """
    Import one cycle module in a fresh process.

    Args:
        module: Dotted module name from the cycle check.

    Returns:
        None. The test fails when the import fails, or when ``src.utils``
        or ``src.utils.logger`` loads ``src.llm``.
    """
    result = _import_in_fresh_process(module)
    assert result.returncode == 0, (
        f"{module} failed to import\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    if module in _MUST_NOT_LOAD_LLM:
        assert (
            "loaded_llm=False" in result.stdout
        ), f"{module} loaded src.llm\nstdout:\n{result.stdout}"
