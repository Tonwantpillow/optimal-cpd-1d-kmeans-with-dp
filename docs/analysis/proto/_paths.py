"""Run these scripts from the repository root:  python docs/analysis/proto/<script>.py"""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.dirname(__file__))
os.chdir(ROOT)
PROTO = os.path.join("docs", "analysis", "proto")
