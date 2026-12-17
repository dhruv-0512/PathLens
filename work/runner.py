"""M1 zipapp entry point. Never install packages or elevate automatically."""
from pathlens.lab.validate import main

if __name__ == "__main__":
    raise SystemExit(main())
