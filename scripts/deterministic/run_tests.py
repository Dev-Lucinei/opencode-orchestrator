#!/usr/bin/env python3
"""Runner dos testes do protótipo v2 (só código próprio, sem importar o repo).
Uso: python3 run_tests.py
"""
import sys, unittest
from pathlib import Path
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "tests"))
loader = unittest.TestLoader()
# Caminhos absolutos: funciona de qualquer cwd (ex.: make, a partir da raiz do repo)
suite = loader.discover(str(BASE / "tests"), pattern="test_*.py", top_level_dir=str(BASE))
runner = unittest.TextTestRunner(verbosity=2)
result = runner.run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
