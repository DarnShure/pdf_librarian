from functools import cache
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import Session
from sqlalchemy.sql import text
from .config import get_config


@cache
def get_engine(echo=False):
    # connection_uri = 'postgresql://postgres:admin@localhost'
    connection_uri = get_config().get('db', {}).get('connection_uri', 'postgresql://postgres:admin@localhost')
    db_name = get_config().get('db', {}).get('db_name', ':memory:')


    engine_args = {}
    if db_name == ':memory:':
        # check_same_thread and StaticPool makes sure in mem db dont get collected
        engine_args = {
            'connect_args': {"check_same_thread": False},
            'poolclass': StaticPool,
        }

    if 'mysql' in connection_uri:
        engine = create_engine(
            f'{connection_uri}',
        )
        with engine.connect() as connection:
            connection.execute(text(f"CREATE DATABASE IF NOT EXISTS {db_name}"))
    return create_engine(
        f'{connection_uri}/{db_name}',
        echo=echo,
        **engine_args
    )


def get_session() -> Session:
    return Session(get_engine())

# def check_db_version_consistency():
#     """
#     Check if the database version is consistent with the expected version.
#     """
#     import os, json
#     config_db_version = get_config().get('db', {}).get('version', '0.0.0')
#     config_db_name = get_config().get('db', {}).get('db_name', 'Miscar_Moscar_Mickymouse')
#     db_info = {
#         "db_version": config_db_version,
#         "db_name": config_db_name
#         }
#     # file exists
#     if os.path.exists('./log/db/version.json'):
#         try:
#             with open('./log/db/version.json', 'r') as f:
#                 db_version_log_info = json.load(f)
#         except json.JSONDecodeError:
#             # if the file is corrupted, create a new one
#             with open('./log/db/version.json', 'w') as f:
#                 json.dump(db_info, f)
#             return False
#         # check version
#         if db_version_log_info['db_version'] == config_db_version and db_version_log_info['db_name'] == config_db_name:
#             return True
#         else:
#             # update version
#             with open('./log/db/version.json', 'w') as f:
#                 json.dump(db_info, f)
#             return False
#     else:
#         os.makedirs('./log/db', exist_ok=True)
#         with open('./log/db/version.json', 'w') as f:
#             json.dump(db_info, f)
#         return False
    


