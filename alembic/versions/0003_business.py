from alembic import op
from app.db.business import (
    Assessment,
    Wallet,
    Ledger,
    Payment,
    Subscription,
    Usage,
    Audit,
)

revision = "0003_business"
down_revision = "0002_chat_integrity"


def upgrade():
    for model in (Assessment, Wallet, Ledger, Payment, Subscription, Usage, Audit):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; restore backup")
