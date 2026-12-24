"""Seed default company watchlists for existing users."""

import sqlalchemy as sa
from alembic import op

revision = "c4d15e6a7b80"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None

DEFAULT_WATCHLISTS = (
    ("Nvidia", "Nvidia"),
    ("Google", "Google"),
    ("Meta", "Meta"),
    ("Apple", "Apple"),
    ("Amazon", "Amazon"),
)


def upgrade() -> None:
    user_table = sa.table("user", sa.column("id", sa.Uuid()))
    watchlist_table = sa.table(
        "watchlist",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("query", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("owner_id", sa.Uuid()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )

    for name, query in DEFAULT_WATCHLISTS:
        existing_watchlist = watchlist_table.alias("existing_watchlist")
        users_without_query = (
            sa.select(
                sa.func.uuid_generate_v4(),
                sa.literal(name),
                sa.literal(query),
                sa.true(),
                user_table.c.id,
                sa.func.current_timestamp(),
                sa.func.current_timestamp(),
            )
            .select_from(user_table)
            .where(
                ~sa.exists(
                    sa.select(sa.literal(1))
                    .select_from(existing_watchlist)
                    .where(
                        existing_watchlist.c.owner_id == user_table.c.id,
                        sa.func.lower(existing_watchlist.c.query) == query.lower(),
                    )
                )
            )
        )
        op.execute(
            sa.insert(watchlist_table).from_select(
                [
                    "id",
                    "name",
                    "query",
                    "is_active",
                    "owner_id",
                    "created_at",
                    "updated_at",
                ],
                users_without_query,
            )
        )


def downgrade() -> None:
    pass
