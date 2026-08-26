"""WoOps typed tool wrappers — IO only, no business logic.

Each module exposes one or more thin async wrappers around a real CLI / library
call. They return Pydantic models (see `woops.src.schemas.tool_io`). No wrapper
makes a decision about *what to do* with the result; the agent decides.
"""
