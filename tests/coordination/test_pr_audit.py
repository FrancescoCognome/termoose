from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import py_compile
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker.pr_audit import (PrAuditError, run_trusted_auditor_preflight,
                                            run_trusted_readonly_audit)
