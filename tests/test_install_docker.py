from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from scripts import install_docker as installer

def result(code=0,out='1',err=''):
    return SimpleNamespace(returncode=code,stdout=out,stderr=err)

def test_matching_password_never_changes_database(monkeypatch):
    command=Mock(return_value=result())
    monkeypatch.setattr(installer,'db_command',command)
    installer.ensure_db_auth()
    command.assert_called_once_with(installer.AUTH_PROBE)

def test_mismatched_password_recovers_then_verifies(monkeypatch):
    command=Mock(side_effect=[result(2,'','FATAL: password authentication failed for user "service"'),result(0,''),result()])
    monkeypatch.setattr(installer,'db_command',command)
    installer.ensure_db_auth()
    assert [c.args[0] for c in command.call_args_list]==[installer.AUTH_PROBE,installer.AUTH_REPAIR,installer.AUTH_PROBE]

def test_network_failure_never_changes_password(monkeypatch):
    command=Mock(return_value=result(2,'','connection refused'))
    monkeypatch.setattr(installer,'db_command',command)
    with pytest.raises(RuntimeError,match='не выполнялось'):
        installer.ensure_db_auth()
    command.assert_called_once_with(installer.AUTH_PROBE)

def test_socket_repair_failure_does_not_delete_data(monkeypatch):
    command=Mock(side_effect=[result(2,'','password authentication failed for user "service"'),result(2,'','local access denied')])
    monkeypatch.setattr(installer,'db_command',command)
    with pytest.raises(RuntimeError,match='База сохранена'):
        installer.ensure_db_auth()
    assert command.call_count==2

def test_repair_must_pass_network_verification(monkeypatch):
    rejected=result(2,'','password authentication failed for user "service"')
    command=Mock(side_effect=[rejected,result(0,''),rejected])
    monkeypatch.setattr(installer,'db_command',command)
    with pytest.raises(RuntimeError,match='повторная проверка'):
        installer.ensure_db_auth()
    assert command.call_count==3


def test_installer_recreates_only_web_after_database_auth(monkeypatch):
    events=[]
    monkeypatch.setattr(installer,'ensure_env',lambda:events.append('env'))
    monkeypatch.setattr(installer,'ensure_db_auth',lambda:events.append('auth'))
    def run(*args,**kwargs):
        events.append(args)
        return result(out='{"services":{"web":{"ports":[]}}}')
    monkeypatch.setattr(installer,'run',run)
    installer.main()
    assert events==[
        'env',
        ('up','-d','--wait','db'),
        'auth',
        ('up','-d','--build','--wait','--remove-orphans','--no-deps','--force-recreate','web'),
        ('up','-d','--build','--wait','--no-deps','--force-recreate','site'),
        ('config','--format','json'),
    ]

def test_installer_does_not_start_web_if_database_auth_fails(monkeypatch):
    monkeypatch.setattr(installer,'ensure_env',lambda:None)
    monkeypatch.setattr(installer,'ensure_db_auth',Mock(side_effect=RuntimeError('db unavailable')))
    run=Mock()
    diagnostic=Mock()
    monkeypatch.setattr(installer,'run',run)
    monkeypatch.setattr(installer.subprocess,'run',diagnostic)
    with pytest.raises(SystemExit) as exc:
        installer.main()
    assert exc.value.code==1
    run.assert_called_once_with('up','-d','--wait','db')
    logs=diagnostic.call_args_list[-1].args[0]
    assert '--since' in logs and '--timestamps' in logs
