from src.chunking.directory import Directory 
from src.common.log import setup_log

setup_log()

dir = Directory('tests/primary_sources/basic')

# 1. Read the documents and collate a list of basic nodes.
dir.nodes

# Optional
# 2. Collate nodes of the same type
dir.text.plain
dir.text.elements

dir.as_db('cache/basic0.db')
# The goal is changing, I can't really take that. 
# I am starting to want to make this project into a git-like system, where the main value-added is reactive persistance...

# It's time to cut it project in half before it runs out of control.