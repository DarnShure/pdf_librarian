

import os
import posixpath
import tempfile
import mlflow
import contextlib

MLFLOW_PATH = 'file:///mlflow_tmp/mlruns'


@contextlib.contextmanager
def log_artifact_helper(artifact_file):
    """
    Yields a temporary path to store a file, and then calls `log_artifact` against that path.

    :param artifact_file: The run-relative artifact file path in posixpath format.
    :return: Temporary path to store a file.
    """
    norm_path = posixpath.normpath(artifact_file)
    filename = posixpath.basename(norm_path)
    artifact_dir = posixpath.dirname(norm_path)
    artifact_dir = None if artifact_dir == "" else artifact_dir

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = os.path.join(tmp_dir, filename)
        yield tmp_path
        mlflow.log_artifact(tmp_path, artifact_dir)
