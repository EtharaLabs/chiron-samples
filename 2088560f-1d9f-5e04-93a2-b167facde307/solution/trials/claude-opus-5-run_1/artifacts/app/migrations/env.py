from logging.config import fileConfig

import sqlalchemy as sa
from alembic import context
from sqlalchemy import engine_from_config, pool

from api.config import settings
from api.db import Model
from api import models  # noqa: F401

# The constraint names that the migrations of the original project were
# written with. They are used for the migrations only, so that a database
# built by these migrations is the one the original migrations built.
NAMING_CONVENTION = {
    'ix': 'ix_%(column_0_label)s',
    'uq': 'uq_%(table_name)s_%(column_0_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    'pk': 'pk_%(table_name)s',
}

# this is the Alembic Config object, which provides access to the values
# within the .ini file in use
config = context.config

# interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# the database to migrate comes from the configuration of the application
config.set_main_option('sqlalchemy.url',
                       settings.DATABASE_URL.replace('%', '%%'))

# the metadata of the models, for 'autogenerate' support
target_metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)
for table in Model.metadata.tables.values():
    table.to_metadata(target_metadata)


def run_migrations_offline() -> None:
    """Run migrations without a database connection."""
    context.configure(
        url=config.get_main_option('sqlalchemy.url'),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={'paramstyle': 'named'},
        render_as_batch=True,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations with a connection to the database."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix='sqlalchemy.',
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
