"""
_cy_hook.py - Pure Python Fallback Loader for Windows environments with AppLocker/WDAC
"""
import sys
import os
import importlib.util

class PurePythonLoaderFinder:
    def find_spec(self, fullname, path, target=None):
        if 'sqlalchemy' in fullname and fullname.endswith('_cy'):
            for p in path or []:
                py_path = os.path.join(p, fullname.split('.')[-1] + '.py')
                if os.path.isfile(py_path):
                    return importlib.util.spec_from_file_location(fullname, py_path)
        return None

if not any(isinstance(f, PurePythonLoaderFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, PurePythonLoaderFinder())
