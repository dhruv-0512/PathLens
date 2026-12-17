"""Compatibility launcher for python -m scripts.security_analysis."""
import json
from pathlens.security_analysis import *

if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
