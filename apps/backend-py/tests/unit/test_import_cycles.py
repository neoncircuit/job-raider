"""
Tests that utility imports do not load the llm package.

Each module is imported in a fresh isolated process. ``src.utils`` and
``src.utils.logger`` are imported again without ``src/__init__.py``.
``src.llm`` must stay unloaded on that second import.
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


def _import_in_fresh_process(
    module: str, *, skip_package_init: bool
) -> subprocess.CompletedProcess[str]:
    """
    Import one module with ``python -I`` in a new process.

    When ``skip_package_init`` is true, the child registers ``src`` before
    the import. ``src/__init__.py`` then does not run. That file imports
    the application, and the application imports the llm package. The
    check can then see whether the named module itself loads ``src.llm``.

    Args:
        module: Dotted module name to import.
        skip_package_init: When true, do not run ``src/__init__.py``.

    Returns:
        Completed process. Stdout contains ``loaded_llm=True`` or
        ``loaded_llm=False``.
    """
    register_src = ""
    if skip_package_init:
        register_src = (
            "import types\n"
            "from pathlib import Path\n"
            "src_pkg = types.ModuleType('src')\n"
            "src_pkg.__path__ = [str(Path(backend) / 'src')]\n"
            "src_pkg.__package__ = 'src'\n"
            "sys.modules['src'] = src_pkg\n"
        )
    code = (
        "import sys\n"
        f"backend = {str(_BACKEND_DIR)!r}\n"
        "sys.path.insert(0, backend)\n"
        f"{register_src}"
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
        or ``src.utils.logger`` loads ``src.llm`` without the package init.
    """
    result = _import_in_fresh_process(module, skip_package_init=False)
    assert result.returncode == 0, (
        f"{module} failed to import\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    if module not in _MUST_NOT_LOAD_LLM:
        return
    cycle_result = _import_in_fresh_process(module, skip_package_init=True)
    assert cycle_result.returncode == 0, (
        f"{module} failed to import without the package init\n"
        f"stdout:\n{cycle_result.stdout}\n"
        f"stderr:\n{cycle_result.stderr}"
    )
    assert (
        "loaded_llm=False" in cycle_result.stdout
    ), f"{module} loaded src.llm\nstdout:\n{cycle_result.stdout}"
