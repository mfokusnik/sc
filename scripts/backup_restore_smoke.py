"""CI only: real backup, restore into a fresh uniquely named database, verify data.

Never accepts a user-supplied target name; never drops or restores over service.
The source is the disposable, seeded Compose test stack.
"""
import os
import json
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from backup import compose, create_backup

TABLES=('clients','orders','order_comments','personal_notes','order_lines','order_payments','documents','attachments','users','wage_entries','portal_accounts')
def fingerprint(database):
    parts=[
        f"SELECT '{table}', count(*), coalesce(md5(string_agg(md5(to_jsonb(t)::text),'' ORDER BY id)),'') FROM {table} AS t"
        for table in TABLES
    ]
    parts.extend(f"SELECT '{table}', count(*), coalesce(md5(string_agg(md5(to_jsonb(t)::text),'' ORDER BY {keys})), '') FROM {table} AS t" for table,keys in [('discussion_subscriptions','user_id,scope'),('comment_reactions','comment_id,user_id,reaction'),('personal_bookmarks','user_id,order_id'),('user_workspaces','user_id'),('staff_profiles','user_id'),('customer_tracking','order_id'),('portal_sessions','token_hash'),('portal_grants','account_id,order_id'),('portal_challenges','email,purpose')])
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
        source_revision=compose('psql','-U','service','-d','service','-X','-At','-v','ON_ERROR_STOP=1','-c','SELECT version_num FROM alembic_version',capture_output=True,text=True).stdout.strip()
        if not baseline or 'orders|0|' in baseline:
            raise RuntimeError('Expected seeded source database')
        # The host CLI remains supported. Also exercise the administrator download
        # against the disposable PostgreSQL stack and restore that actual download.
        local_dump=create_backup(Path(directory))
        assert local_dump.stat().st_size>0
        origin='http://127.0.0.1:'+os.environ.get('APP_PORT','9232')
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        login=urllib.request.Request(origin+'/api/login',data=json.dumps({'login':'owner','password':'test-password-123'}).encode(),headers={'Content-Type':'application/json'})
        with opener.open(login,timeout=20) as response:
            assert response.status==200
        with opener.open(origin+'/api/system/backup-status',timeout=20) as response:
            assert json.load(response)['available']
        dump=Path(directory)/'downloaded.dump'
        with opener.open(origin+'/api/system/backup',timeout=660) as response, dump.open('wb') as output:
            assert response.status==200 and response.headers.get('Content-Disposition')
            import shutil
            shutil.copyfileobj(response,output)
        with dump.open('rb') as source:
            assert source.read(5)==b'PGDMP'
        try:
            compose('createdb','-U','service','-T','template0',target)
            created=True
            with dump.open('rb') as source:
                compose('pg_restore','-U','service','-d',target,'--no-owner','--exit-on-error',stdin=source)
            if fingerprint(target)!=baseline:
                raise RuntimeError('Restored core table fingerprints differ')
            revision=compose('psql','-U','service','-d',target,'-X','-At','-v','ON_ERROR_STOP=1',
                             '-c','SELECT version_num FROM alembic_version',capture_output=True,text=True).stdout.strip()
            if not source_revision or revision!=source_revision:
                raise RuntimeError('Unexpected restored schema revision')
            print('PASS: database backup and isolated restore; core table fingerprints match')
        finally:
            if created:
                compose('dropdb','-U','service',target)

if __name__=='__main__':
    main()
