#! /usr/bin/env python
# cython: language_level=3
# distutils: language=c++

import ast
from contextlib  import ExitStack, contextmanager
from dataclasses import dataclass
import dis
import hashlib
import importlib
import inspect
from io          import StringIO
import logging
import multiprocessing
import os
from pathlib     import Path
import platform
import re
import shlex
import shutil
import socket
import subprocess
from subprocess  import Popen
import sys
import sysconfig
import time
import tomllib
from types       import *
from typing      import *

#def is_bundled() -> bool:
#    logging.info(f'is_bundled()')
#    # PyInstaller / Auto-py-to-exe style bundling
#    if not getattr(sys, 'frozen', False):
#        logging.info(f'False | {sys.argv}')
#        return False
#    if not hasattr(sys, '_MEIPASS'):
#        logging.info(f'False | {sys.argv}')
#        return False
#    logging.info(f'True | {sys.argv}')
#    return True
#
#def is_compiled(main_file: str | None) -> bool:
#    logging.info(f'is_compiled({main_file})')
#    if not main_file:
#        logging.info(f'False | {sys.argv}')
#        return False
#    # If the entry point isn't a standard python source extension,
#    # it's likely a .so, .pyd, or .c compiled via Cython or Nuitka.
#    ext   :Path = Path(main_file).suffix.lower()
#    result:bool = ext not in ['.py', '.pyx'] # TODO file magic ?
#    logging.info(f'{result} | {sys.argv}')
#    return result
#
#def is_installed(main_file: str | None) -> bool:
#    logging.info(f'is_installed({main_file})')
#    if not main_file:
#        logging.info(f'False | {sys.argv}')
#        return False
#    # Check if we live in site-packages or dist-packages
#    main_path:str  = str(Path(main_file).resolve())
#    result   :bool = any(p in main_path for p in ['site-packages', 'dist-packages'])
#    logging.info(f'{result} | {sys.argv}')
#    return result
#
##@dataclass(frozen=True)
##class ExecutionMode:
##    is_bundled: bool
##    is_compiled: bool
##    is_installed: bool
##    is_raw: bool
##
##    def __post_init__(self):
##        # A simple XOR-like validation: is_raw should be True ONLY 
##        # if no other 'transformation' flags are set.
##        transformed = any([self.is_bundled, self.is_compiled, self.is_installed])
##        if self.is_raw == transformed:
##            raise ValueError(f"Inconsistent ExecutionMode: raw={self.is_raw}, transformed={transformed}")
##
##    def __getitem__(self, item):
##        # Support the mode['is_raw'] syntax used in your main()
##        return getattr(self, item)
##
##def get_execution_mode() -> ExecutionMode:
##    # Fallback chain for finding the 'main' file
##    main_mod = sys.modules.get('__main__')
##    main_file = getattr(main_mod, '__file__', None)
##
##    # If __file__ is None (e.g. interactive shell), use sys.argv[0] if it exists
##    if not main_file and sys.argv:
##        main_file = sys.argv[0]
##
##    return ExecutionMode(
##        is_bundled  =is_bundled(),
##        is_compiled =is_compiled(main_file),
##        is_installed=is_installed(main_file),
##        is_raw      =not (is_bundled() or is_compiled(main_file) or is_installed(main_file)),)

def is_bundled() -> bool:
    """True if running as a PyInstaller/Standalone binary."""
    return getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS')

def is_compiled() -> bool:
    """True if the entry point is a binary (.so, .pyd) rather than source."""
    main_mod = sys.modules.get('__main__')
    main_file = getattr(main_mod, '__file__', None)
    if not main_file:
        return False
    return Path(main_file).suffix.lower() not in ['.py', '.pyx']

def is_raw() -> bool:
    """True if we are running straight from the source tree."""
    return not (is_bundled() or is_compiled())

#def is_venv() -> bool: # NOTE from ia_venv import is_venv
#    """Detects if we are inside a PEP 405 virtual environment."""
#    return sys.prefix != getattr(sys, 'base_prefix', sys.prefix)

def is_debian() -> bool:
    """True if running from Debian's system-managed dist-packages."""
    main_mod = sys.modules.get('__main__')
    main_file = getattr(main_mod, '__file__', None)
    if not main_file:
        return False
    # Standard Debian/Ubuntu Python path
    return 'dist-packages' in Path(main_file).parts

def is_user_pip() -> bool:
    """True if installed via 'pip install --user'."""
    main_mod = sys.modules.get('__main__')
    main_file = getattr(main_mod, '__file__', None)
    if not main_file:
        return False
    return str(Path.home()) in str(Path(main_file).resolve())

def is_installed() -> bool:
    """General check: Is it in any site-packages or dist-packages?"""
    main_mod = sys.modules.get('__main__')
    main_file = getattr(main_mod, '__file__', None)
    if not main_file:
        return False
    path_str = str(Path(main_file).resolve())
    return any(p in path_str for p in ['site-packages', 'dist-packages'])

def is_module_run() -> bool:
    """True if executed via 'python -m package'."""
    # When using -m, __package__ is defined in __main__
    main_mod = sys.modules.get('__main__')
    return bool(main_mod and getattr(main_mod, '__package__', None))
