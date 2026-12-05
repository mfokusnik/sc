"""Initialize storage, optionally issue a short-lived first-run setup code."""
import argparse
import sys
from fastapi import HTTPException
from .db import SessionLocal
from .models import Organization, SetupState
from .setup import initialized, issue_setup_code

def bootstrap():
    with SessionLocal.begin() as db:
        if not db.get(Organization,1): db.add(Organization(id=1))
        if not db.get(SetupState,1): db.add(SetupState(id=1))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--setup-code',action='store_true',help='Issue a one-time initial administrator setup code')
    args=parser.parse_args()
    bootstrap()
    if args.setup_code:
        try:
            with SessionLocal.begin() as db:
                code=issue_setup_code(db)
        except HTTPException as e:
            print(e.detail,file=sys.stderr)
            return 2
        # Only an explicit local operator command prints the secret, never normal startup.
        print(code)
    return 0

if __name__=='__main__':raise SystemExit(main())
