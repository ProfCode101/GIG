"""Imports every feature's models.py so Base.metadata and the mapper registry are complete.

Relationships between modules are declared by class name, so all of these must be
imported before the first query (app startup) and before Alembic autogenerate.
Add a line here whenever a new app/modules/<feature>/models.py is created.
"""

from app.modules.audit import models as audit  # noqa: F401
from app.modules.auth import models as auth  # noqa: F401
from app.modules.catalog import models as catalog  # noqa: F401
from app.modules.chat import models as chat  # noqa: F401
from app.modules.deliveries import models as deliveries  # noqa: F401
from app.modules.disputes import models as disputes  # noqa: F401
from app.modules.files import models as files  # noqa: F401
from app.modules.jobs import models as jobs  # noqa: F401
from app.modules.locations import models as locations  # noqa: F401
from app.modules.moderation import models as moderation  # noqa: F401
from app.modules.notifications import models as notifications  # noqa: F401
from app.modules.payments import models as payments  # noqa: F401
from app.modules.platform import models as platform  # noqa: F401
from app.modules.profiles import models as profiles  # noqa: F401
from app.modules.proposals import models as proposals  # noqa: F401
from app.modules.reviews import models as reviews  # noqa: F401
from app.modules.users import models as users  # noqa: F401
from app.modules.verification import models as verification  # noqa: F401
