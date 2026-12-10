from alembic import op
from sqlalchemy.orm import Session

from app.db.subscription_plan import SubscriptionPlan
from app.services.plans import seed_plans

revision = "0007_subscription_plans"
down_revision = "0006_rbac"


def upgrade():
    conn = op.get_bind()
    SubscriptionPlan.__table__.create(conn, checkfirst=True)
    with Session(bind=conn) as s:
        seed_plans(s)
        s.flush()


def downgrade():
    raise RuntimeError("Restore backup instead")
