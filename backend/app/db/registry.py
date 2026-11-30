"""Import every ORM model module so that all mappers can be configured.

Models refer to each other by class name (for example `Institution.country` -> "Country").
SQLAlchemy resolves those names when the first query runs, and fails if a model module was
never imported. The API gets them all through its routers, but a process that does not load
the routers (a Celery worker, a standalone script) must import this module first.
"""

from app.modules.admin import models as admin_models
from app.modules.ai_infra import models as ai_infra_models
from app.modules.billing import models as billing_models
from app.modules.institutions import models as institutions_models
from app.modules.messaging import models as messaging_models
from app.modules.providers import models as providers_models
from app.modules.rag_infra import models as rag_infra_models
from app.modules.users import models as users_models

__all__ = [
    "admin_models",
    "ai_infra_models",
    "billing_models",
    "institutions_models",
    "messaging_models",
    "providers_models",
    "rag_infra_models",
    "users_models",
]
