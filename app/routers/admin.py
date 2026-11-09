import logging
import os
import subprocess
import sys
from pathlib import Path

import fastapi

logger = logging.getLogger("server")
router = fastapi.APIRouter()

# app/routers/admin.py -> repo root, where tests/ lives
PROJECT_ROOT = Path(__file__).resolve().parents[2]


@router.post("/test")
def run_tests():
    """Run the pytest suite (tests/) against the live ESV API; needs ESV_KEY/API_KEY from env."""
    try:
        # subprocess, not in-process: pytest's import/assert hooks shouldn't run inside the server
        proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "--color=no"],
                              cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        logger.error("/test timed out")
        raise fastapi.HTTPException(status_code=504, detail="Tests timed out after 120s")
    logger.info(f"/test: exit code {proc.returncode}")
    output = proc.stdout + proc.stderr
    for name in ("ESV_KEY", "API_KEY"):  # tracebacks can echo request headers/urls; never return the keys
        if os.environ.get(name):
            output = output.replace(os.environ[name], f"<{name}>")
    return {"passed": proc.returncode == 0, "exit_code": proc.returncode, "output": output}
