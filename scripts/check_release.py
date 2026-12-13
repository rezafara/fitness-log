"""Verify historical bundles remain available in a newly built release."""
import sys
from pathlib import Path
from build_site import compare_releases
compare_releases(Path(sys.argv[1]),Path(sys.argv[2]))
print('OK: all previous program versions preserved')
