import argparse
import os
import sys
from .backend import Backend
from .catalog import Catalog
from .documentation import Documentation
from .server import Server

def main():
    ap=argparse.ArgumentParser(description='Native Linux KOMPAS MCP (stdio only)')
    ap.add_argument('--kompas-bin',required=True,help='KOMPAS Bin directory containing ksapi.py')
    args=ap.parse_args()
    backend=Backend(args.kompas_bin)
    if not (backend.bin_dir/'ksapi.py').is_file():
        ap.error(f'--kompas-bin: {backend.bin_dir} does not contain ksapi.py')
    # Keep original pipe exclusively for JSON-RPC. Even native fd 1 writes go to stderr.
    protocol=os.fdopen(os.dup(sys.stdout.fileno()),'w',encoding='utf-8',buffering=1)
    sys.stdout.flush();os.dup2(sys.stderr.fileno(),sys.stdout.fileno())
    sys.stdout=sys.stderr
    catalog=Catalog(backend,Documentation())
    try:Server(catalog,protocol).run(sys.stdin)
    except (BrokenPipeError,KeyboardInterrupt):pass
    finally:protocol.close()
    return 0

if __name__=='__main__':raise SystemExit(main())
