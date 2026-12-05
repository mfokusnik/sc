"""Create a private PostgreSQL dump from the running SC Compose stack.

No external services, no container changes, no automatic deletion or restore.
Run from any directory: python scripts/backup.py [--directory /secure/path].
"""
import argparse
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]

def compose(*args, **kwargs):
    return subprocess.run(['docker', 'compose', 'exec', '-T', 'db', *args],
                          cwd=ROOT, check=True, **kwargs)

def create_backup(directory: Path) -> Path:
    directory = directory.expanduser().resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == 'posix' and directory.stat().st_mode & 0o077:
        raise PermissionError('Каталог резервных копий должен быть доступен только владельцу (chmod 700).')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    destination = directory / f'sc-{stamp}-{uuid4().hex[:12]}.dump'
    fd, temporary = tempfile.mkstemp(prefix='.sc-', suffix='.partial', dir=directory)
    tmp = Path(temporary)
    try:
        with os.fdopen(fd, 'wb') as output:
            compose('pg_dump', '-U', 'service', '-d', 'service', '-Fc', '--no-password', stdout=output)
            output.flush()
            os.fsync(output.fileno())
        if tmp.stat().st_size == 0:
            raise RuntimeError('Получен пустой дамп.')
        with tmp.open('rb') as source:
            compose('pg_restore', '--list', stdin=source, stdout=subprocess.DEVNULL)
        os.replace(tmp, destination)
        return destination
    finally:
        tmp.unlink(missing_ok=True)

def main():
    parser = argparse.ArgumentParser(description='Локальная резервная копия SC (PostgreSQL)')
    parser.add_argument('--directory', type=Path, default=ROOT / 'backups')
    args = parser.parse_args()
    path = create_backup(args.directory)
    print(f'Дамп создан и оглавление проверено: {path} ({path.stat().st_size} байт)')
    print('Это не проверка восстановления. Храните копию защищённо и отдельно от сервера.')

if __name__ == '__main__':
    main()
