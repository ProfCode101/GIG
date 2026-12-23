"""Create the demo accounts automatically when the backend starts, if .env asks for them.

    DEMO_ACCOUNT_PASSWORD=...   -> demo.user@example.com: verified client + gig worker, logs straight in
    DEMO_MEMBERS_PASSWORD=...   -> 10 demo members with fake "SAMPLE" ID photos for the admin review demo,
                                   plus finished tasks and reviews for the public profile demo
                                   and a funded job with applicants for the hiring demo,
                                   plus member reports and one suspended member for the safety demo

Leave them empty (the default) and nothing is created. The passwords live only in each machine's .env,
never in the code. Accounts that already exist are kept as they are (only their password follows .env),
so approvals and rejections made during a demo survive a restart. To start the demo over, run
    docker exec gig_backend python -m app.modules.admin.seed_demo_members --password ... --reset
"""

import logging
import sys
from os import getenv

from app.modules.admin import make_demo_account, seed_demo_members
from app.modules.applicants import seed_demo_applicants
from app.modules.my_dashboard import seed_demo_worker
from app.modules.public_profiles import seed_demo_history
from app.modules.safety import seed_demo_safety

logger = logging.getLogger("uvicorn.error")


def ensure_demo_accounts() -> None:
    if "pytest" in sys.modules:  # never touch the real database from the test suite
        return
    for variable, command in (
        ("DEMO_ACCOUNT_PASSWORD", make_demo_account),
        ("DEMO_MEMBERS_PASSWORD", seed_demo_members),
        ("DEMO_MEMBERS_PASSWORD", seed_demo_history),  # needs the demo account, so it runs after it
        ("DEMO_MEMBERS_PASSWORD", seed_demo_applicants),  # a funded job with applicants, for the hiring demo
        ("DEMO_MEMBERS_PASSWORD", seed_demo_worker),  # applications and active work for the worker dashboard
        ("DEMO_MEMBERS_PASSWORD", seed_demo_safety),  # member reports and a suspended member for the admin demo
    ):
        password = getenv(variable) or ""
        if not password:
            continue
        try:
            command.main(["--password", password])
        except Exception:  # a demo account must never stop the API from starting
            logger.exception("Could not create the demo accounts from %s", variable)
