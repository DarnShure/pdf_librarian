from loguru import logger
import os

from common.config import get_config


# Redirect uvicorn and fastapi log later
# import logging
# def lo():
#     loggers = [logging.getLogger(name) for name in logging.root.manager.loggerDict]
#     print(loggers)
#     for logger in loggers:
#         for sub in ['fastapi', 'uvicorn']:
#             if sub in logger.name:
#                 print(logger.name, logger)
#                 break


def make_filter(name):
    def filter(record):
        return record["extra"].get("name") == name
    return filter


def log_msg(msg):
    print(msg.record)


def setup_log():
    log_config = get_config().get('log', {})

    if not log_config.get('do_print', False):
        logger.remove(0)

    log_folder = log_config['path']

    # log writing config
    file_config = log_config.get('files', {})
    if 'default' in file_config:
        default_config = file_config.get('default', {})
        del file_config['default']
    else:
        default_config = {}

    for name, partial_config in file_config.items():
        config = default_config.copy()
        config.update(partial_config)

        logger.add(
            # log_msg,
            os.path.join(log_folder, f'{name}/{name}.log'),
            filter=make_filter(name),
            **config,
        )

    # config = log_config.get('config', {})
    # for name in log_config.get('files', []):
    #     logger.add(
    #         # log_msg,
    #         os.path.join(log_folder, f'{name}/{name}.log'),
    #         filter=make_filter(name),
    #         **config,
    #     )
