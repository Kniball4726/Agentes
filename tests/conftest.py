import pytest

import src.auth.password as auth_password


@pytest.fixture(autouse=True)
def _clave_master_de_pruebas(monkeypatch):
    """El sistema ya no tiene clave master por defecto: las pruebas definen una explícita y reproducible."""
    monkeypatch.setenv("STOCKAGENT_MASTER_PASSWORD", "master1713")
    monkeypatch.delenv("STOCKAGENT_MASTER_USER", raising=False)


@pytest.fixture(autouse=True)
def _acelerar_pbkdf2_en_tests(monkeypatch, request):
    """Reduce iteraciones PBKDF2 solo durante tests generales para acelerar CI local.

    No modifica `src.auth.models.PASSWORD_ITERATIONS` (600_000 en producción) y respeta
    los tests marcados con `@pytest.mark.real_pbkdf2`.
    """
    if request.node.get_closest_marker("real_pbkdf2") is not None:
        return
    monkeypatch.setattr(auth_password, "PASSWORD_ITERATIONS", 1_000)
