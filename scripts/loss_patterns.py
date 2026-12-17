"""Compatibility launcher for python -m scripts.loss_patterns."""
import json
from pathlens.loss_patterns import *

if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
