from src.chunking.directory import Directory
from loguru import logger

dir = Directory('tests/primary_sources/only_one')
logger.info(dir.text.plain)
logger.info(dir.text.tables)

# # Optional
dir.as_db()


# Is it possible to make it reactive?
# What I'm trying to do here, has already been done by Marimo.
# I should focus on the main value - added.