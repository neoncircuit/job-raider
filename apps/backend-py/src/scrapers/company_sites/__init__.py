"""
Company career-site boards: public ATS job-board readers.

Step 1 exposes ``read_board`` for each supported ATS with an injected HTTP
fetch, so unit tests need no network.
"""

from .readers import read_board
from .types import AtsProvider, BoardReadResult, FetchFn

__all__ = ["AtsProvider", "BoardReadResult", "FetchFn", "read_board"]
