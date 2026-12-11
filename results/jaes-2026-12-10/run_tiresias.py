import os
import platform
import sys
import types
from collections import namedtuple

from aar_benchmark import networks
from aar_benchmark.cli import main

# Windows shim: aar_benchmark/networks.py (383ae15, line 254) calls os.uname(), which only
# exists on POSIX. Give that one module an `os` that also has uname(), built from
# platform.uname(); the global os module is untouched (numpy and others test for it).
if not hasattr(os, "uname"):
    _Uname = namedtuple("uname_result", "sysname nodename release version machine")
    _u = platform.uname()
    _os = types.ModuleType("os_with_uname")
    _os.__dict__.update(os.__dict__)
    _os.uname = lambda: _Uname(_u.system, _u.node, _u.release, _u.version, _u.machine)
    networks.os = _os

if __name__ == "__main__":
    main(sys.argv[1:])
