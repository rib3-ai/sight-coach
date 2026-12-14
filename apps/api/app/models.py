"""Import every model so SQLAlchemy and Alembic see the full schema."""

from app.admin.models import *  # noqa: F403
from app.bookings.models import *  # noqa: F403
from app.coaches.models import *  # noqa: F403
from app.core.models import *  # noqa: F403
from app.disputes.models import *  # noqa: F403
from app.ledger.models import *  # noqa: F403
from app.notifications.models import *  # noqa: F403
from app.players.models import *  # noqa: F403
from app.reviews.models import *  # noqa: F403
from app.sessions.models import *  # noqa: F403
from app.users.models import *  # noqa: F403
