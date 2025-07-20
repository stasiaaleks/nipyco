from nipyco.ioc import once

from .monkeypatch import monkeypatch_django


@once
def monkeypatch_django_once():
    monkeypatch_django()


monkeypatch_django_once()
