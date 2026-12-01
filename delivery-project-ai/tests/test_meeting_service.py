from src.meeting_service import provider_configured, _graph_timezone


def test_google_config_detection(monkeypatch):
    for key in ['GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_REFRESH_TOKEN']:
        monkeypatch.delenv(key, raising=False)
    assert provider_configured('google') is False
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'id')
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'secret')
    monkeypatch.setenv('GOOGLE_REFRESH_TOKEN', 'refresh')
    assert provider_configured('google') is True


def test_outlook_config_detection(monkeypatch):
    for key in ['MS_TENANT_ID', 'MS_CLIENT_ID', 'MS_CLIENT_SECRET']:
        monkeypatch.delenv(key, raising=False)
    assert provider_configured('outlook') is False
    monkeypatch.setenv('MS_TENANT_ID', 'tenant')
    monkeypatch.setenv('MS_CLIENT_ID', 'client')
    monkeypatch.setenv('MS_CLIENT_SECRET', 'secret')
    assert provider_configured('outlook') is True


def test_common_timezone_aliases():
    assert _graph_timezone('Asia/Kolkata') == 'India Standard Time'
    assert _graph_timezone('Europe/London') == 'GMT Standard Time'
    assert _graph_timezone('UTC') == 'UTC'
