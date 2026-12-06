"""Initialize storage; administrator is created on the first browser visit."""
from .db import SessionLocal
from .models import Organization, SetupState
from .organization_profiles import initial_organization
def bootstrap():
    with SessionLocal.begin() as db:
        if not db.get(Organization,1): db.add(Organization(id=1,**initial_organization()))
        if not db.get(SetupState,1): db.add(SetupState(id=1))
if __name__=='__main__':bootstrap()
