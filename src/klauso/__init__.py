"""Klauso — terminal agentic coding harness."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("klauso")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"
