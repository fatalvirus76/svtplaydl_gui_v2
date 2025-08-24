# dependency_checker.py
import shutil

def check_dependencies():
    """
    Checks for the existence of required command-line tools.
    Returns a dictionary with dependency names as keys and boolean status as values.
    """
    dependencies = {
        "svtplay-dl": shutil.which("svtplay-dl") is not None,
        "ffmpeg": shutil.which("ffmpeg") is not None,
    }
    return dependencies

