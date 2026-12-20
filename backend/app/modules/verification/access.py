"""One identity-verification policy for demo-enabled features."""
from os import getenv

from app.modules.users.models import User
from app.modules.verification import service


def is_demo_verified(user: User) -> bool:
    return getenv('VERIFICATION_DEMO_ENABLED') == '1' and service.verification_store.is_demo_verified(
        user.id, email_verified=user.email_verified_at is not None
    )


def is_identity_verified(user: User) -> bool:
    return user.verification_status == 'verified' or is_demo_verified(user)
