"""Zero-dependency static invariant linter for Swift codebases."""

from .rules import Finding, scan_directory, scan_file, scan_source

__all__ = ["Finding", "scan_directory", "scan_file", "scan_source"]
__version__ = "0.2.0"
