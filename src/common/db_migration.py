

from sqlalchemy import inspect
from sqlalchemy.exc import ProgrammingError
import ast


def migrate_columns(table_class, engine, log):
    inspector = inspect(engine)
    table_name = table_class.__tablename__
    
    # Check if the table exists
    if table_name not in inspector.get_table_names():
        log(f"Table '{table_name}' does not exist.")
        return

    # Retrieve existing columns in the table
    existing_columns = {col['name'] for col in inspector.get_columns(table_name)}
    
    # Check columns in the model
    for column in table_class.__table__.columns:
        if column.name not in existing_columns:
            log(f"Column '{column.name}' is missing in table '{table_name}\
                '. Adding it now...")
            try:

                # Add the missing column
                with engine.connect() as connection:
                    from sqlalchemy.sql import text
                    column_type = column.type.compile(dialect=engine.dialect)
                    connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN \
                                            {column.name} {column_type};"))
                    connection.commit()
                log(f"Column '{column.name}' added successfully.")
            except ProgrammingError as e:
                log(f"Error adding column '{column.name}': {e}")
        else:

            # delete the column from existing_columns set
            existing_columns.remove(column.name)

    # Print remaining columns in the table
    if existing_columns:
        log(f"These columns are not in the model: {existing_columns}")
        for column in existing_columns:
            with engine.connect() as connection:
                from sqlalchemy.sql import text
                connection.execute(text(f"ALTER TABLE {table_name} \
                                        DROp COLUMN {column};"))
                connection.commit()
            log(f"Column '{column}' deleted successfully.")
    for col in inspector.get_columns(table_name):
        log(f"table {table_name} has Column: {col['name']} - Type: {col['type']}")
        

def find_db_class_updates(filepath, log):
    """
    Find all classes in the specified Python file that inherit from Base and
    are named ChatConfigUpdate.

    Args:
        filepath (str): The path to the Python file to parse.

    Returns:
        list: A list containing the names of classes that meet the criteria.
    """
    found_classes = []
    try:
        with open(filepath, 'r', encoding='utf-8') as file:
            content = file.read()
    except FileNotFoundError:
        log("Error: File not found.")
    except Exception as e:
        log(f"Error occurred while reading the file: {e}")

    try:
        tree = ast.parse(content)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    if isinstance(base, ast.Name) and base.id == 'Base':
                        found_classes.append(node.name)
                        break  # Assume we only care about direct inheritance from Base
    except SyntaxError:
        log("Error: Syntax error in the Python file.")
    except Exception as e:
        log(f"Error occurred while parsing or processing the file: {e}")

    return found_classes

def migrate_db(matching_db_orm_classes, engine, log, 
               current_scope_global_variables):
    """
    Migrate the database by ensuring that the tables corresponding to the 
    specified ORM classes have the correct columns. Missing columns will 
    be added, and extra columns will be removed.

    Args:
        matching_db_orm_classes (List[str]): A list of ORM class names to
            be checked and migrated.
        engine (sqlalchemy.engine.Engine): The SQLAlchemy engine connected 
            to the database.
        log (function): A logging function to log messages.
        current_scope_global_variables (dict): A dictionary containing the 
            current scope's global variables.
    """
    for class_name in matching_db_orm_classes:
        class_ = current_scope_global_variables.get(class_name)
        if class_:
            log(f"Processing class: {class_name}")
            migrate_columns(class_, engine, log)
        else:
            log(f"Class '{class_name}' not found in the current scope.")