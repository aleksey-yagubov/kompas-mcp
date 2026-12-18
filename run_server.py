#!/usr/bin/env python3
"""Absolute-path entry point; does not depend on the client's working directory."""
from kompas_mcp.__main__ import main

if __name__ == '__main__':
    raise SystemExit(main())
