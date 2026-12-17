"""Pruebas de regresión para generación y reparación de permisos NTFS en certificados SSL."""

from __future__ import annotations

from pathlib import Path
import subprocess
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
import uvicorn

from src import ssl_manager


def test_asegurar_certificado_ssl_y_carga_uvicorn(tmp_path: Path) -> None:
    cert, key = ssl_manager.asegurar_certificado_ssl(
        tmp_path / "stockagent.crt",
        tmp_path / "stockagent.key",
    )
    assert cert.exists()
    assert key.exists()

    cfg = uvicorn.Config(FastAPI(), ssl_certfile=str(cert), ssl_keyfile=str(key))
    cfg.load()
    assert cfg.ssl is not None


def test_proteger_clave_privada_restablece_acl_si_icacls_falla_o_bloquea_lectura(tmp_path: Path) -> None:
    key_file = tmp_path / "server.key"
    key_file.write_bytes(b"-----BEGIN PRIVATE KEY-----\nDEMO\n-----END PRIVATE KEY-----\n")

    llamadas: list[list[str]] = []

    def _fake_run(cmd, **_kwargs):
        llamadas.append(list(cmd))
        res = MagicMock()
        if "/inheritance:r" in cmd:
            res.returncode = 1  # Simula fallo al resolver usuario en dominio/Azure AD
        else:
            res.returncode = 0
        return res

    with (
        patch.object(ssl_manager.sys, "platform", "win32"),
        patch.object(ssl_manager, "_obtener_sid_usuario_windows", return_value="S-1-5-21-100-200-300-1001"),
        patch.object(ssl_manager.subprocess, "run", side_effect=_fake_run),
    ):
        ssl_manager._proteger_clave_privada(key_file)

    assert any("/grant:r" in c and "*S-1-5-21-100-200-300-1001:(R,W,D)" in c for c in llamadas)
    assert any("/reset" in c for c in llamadas)


def test_reparar_o_validar_par_ssl_repara_permission_error_en_windows(tmp_path: Path) -> None:
    cert, key = ssl_manager.asegurar_certificado_ssl(
        tmp_path / "stockagent.crt",
        tmp_path / "stockagent.key",
    )

    real_ctx = ssl_manager.ssl.SSLContext
    llamadas_load = {"n": 0}

    class _FlakySSLContext:
        def __init__(self, proto):
            self._real = real_ctx(proto)

        def load_cert_chain(self, certfile, keyfile):
            llamadas_load["n"] += 1
            if llamadas_load["n"] == 1:
                raise PermissionError(13, "Permission denied")
            return self._real.load_cert_chain(certfile=certfile, keyfile=keyfile)

    with (
        patch.object(ssl_manager.sys, "platform", "win32"),
        patch.object(ssl_manager.ssl, "SSLContext", _FlakySSLContext),
        patch.object(ssl_manager, "_restablecer_permisos_windows") as mock_reset,
        patch.object(ssl_manager, "_proteger_clave_privada") as mock_protect,
    ):
        ok = ssl_manager._reparar_o_validar_par_ssl(cert, key)

    assert ok is True
    assert llamadas_load["n"] == 2
    assert mock_reset.call_count >= 1
    mock_protect.assert_called_once_with(key)


def test_obtener_sid_usuario_windows_parsea_whoami_csv() -> None:
    salida = '"PC-DEPOSITO\\Operador","S-1-5-21-700129678-3791205408-411939759-1003"\r\n'
    fake_res = subprocess.CompletedProcess(args=["whoami"], returncode=0, stdout=salida, stderr="")
    with (
        patch.object(ssl_manager.sys, "platform", "win32"),
        patch.object(ssl_manager.subprocess, "run", return_value=fake_res),
    ):
        sid = ssl_manager._obtener_sid_usuario_windows()
    assert sid == "S-1-5-21-700129678-3791205408-411939759-1003"


def test_asegurar_certificado_ssl_regenera_si_hay_key_values_mismatch(tmp_path: Path) -> None:
    """Si stockagent.crt y stockagent.key no corresponden entre sí, debe regenerar un par válido."""
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    cert_a, key_a = ssl_manager.asegurar_certificado_ssl(
        dir_a / "stockagent.crt",
        dir_a / "stockagent.key",
    )
    cert_b, key_b = ssl_manager.asegurar_certificado_ssl(
        dir_b / "stockagent.crt",
        dir_b / "stockagent.key",
    )

    # Provocar KEY_VALUES_MISMATCH copiando la clave de B sobre la carpeta A
    key_a.write_bytes(key_b.read_bytes())
    assert ssl_manager._reparar_o_validar_par_ssl(cert_a, key_a) is False

    # asegurar_certificado_ssl debe detectar el mismatch y regenerar un par consistente
    cert_ok, key_ok = ssl_manager.asegurar_certificado_ssl(cert_a, key_a)
    cfg = uvicorn.Config(FastAPI(), ssl_certfile=str(cert_ok), ssl_keyfile=str(key_ok))
    cfg.load()
    assert cfg.ssl is not None
