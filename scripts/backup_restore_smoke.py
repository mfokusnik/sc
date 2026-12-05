"""CI only: real backup, restore into a fresh uniquely named database, verify data.

Never accepts a user-supplied target name; never drops or restores over service.
The source is the disposable, seeded Compose test stack.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from backup import compose, create_backup

TABLES=('clients','orders','order_lines','documents','attachments','users','wage_entries')
def fingerprint(database):
    parts=[
        f"SELECT '{table}', count(*), coalesce(md5(string_agg(md5(to_jsonb(t)::text),'' ORDER BY id)),'') FROM {table} AS t"
        for table in TABLES
    ]
    query=' UNION ALL '.join(parts)+" ORDER BY 1"
    return compose('psql','-U','service','-d',database,'-X','-At','-v','ON_ERROR_STOP=1','-c',query,
                   capture_output=True,text=True).stdout

def main():
    if os.environ.get('GITHUB_ACTIONS')!='true':
        raise SystemExit('This smoke test is only for the disposable GitHub Actions stack.')
    target='sc_restore_ci_'+uuid4().hex
    created=False
    with TemporaryDirectory(prefix='sc-backup-ci-') as directory:
        baseline=fingerprint('service')
        if not baseline or 'orders|0|' in baseline:
            raise RuntimeError('Expected seeded source database')
        dump=create_backup(Path(directory))
        try:
            compose('createdb','-U','service','-T','template0',target)
            created=True
            with dump.open('rb') as source:
                compose('pg_restore','-U','service','-d',target,'--no-owner','--exit-on-error',stdin=source)
            if fingerprint(target)!=baseline:
                raise RuntimeError('Restored core table fingerprints differ')
            revision=compose('psql','-U','service','-d',target,'-X','-At','-v','ON_ERROR_STOP=1',
                             '-c','SELECT version_num FROM alembic_version',capture_output=True,text=True).stdout.strip()
            if revision!='0016':
                raise RuntimeError('Unexpected restored schema revision')
            print('PASS: database backup and isolated restore; core table fingerprints match')
        finally:
            if created:
                compose('dropdb','-U','service',target)

if __name__=='__main__':
    main()
