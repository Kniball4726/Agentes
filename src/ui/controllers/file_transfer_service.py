"""Servicio independiente para transferencia de archivos (subida/descarga vía FilePicker)."""

from __future__ import annotations

import asyncio
import logging
import shutil
import weakref
from pathlib import Path
from typing import Any, Callable

import flet as ft

from ...core.security_utils import resolver_ruta_confinada, sanitizar_componente_archivo

logger = logging.getLogger(__name__)

_PICK_FILES_TIMEOUT_S = 180.0
_ERRORES_PICKER_RECUPERABLES = (
    "not registered",
    "must be added to the page",
    "multiple_request",
    "already active",
    "control with id",
    "session closed",
    "timeout waiting for invokemethod",
    "not found",
    "disposed",
)


def _instalar_guardia_resultados_invoke_sesion(page: Any, retired_ids: set[int]) -> None:
    """Ignora respuestas tardías de FilePicker retirados para no matar el WebSocket de la sesión."""
    if not isinstance(page, ft.Page):
        return
    session = getattr(page, "session", None)
    if session is None or not callable(getattr(session, "handle_invoke_method_results", None)):
        return

    ids_sesion = getattr(session, "_stockagent_retired_picker_ids", None)
    if not isinstance(ids_sesion, set):
        ids_sesion = set()
        session._stockagent_retired_picker_ids = ids_sesion
    if retired_ids:
        ids_sesion.update(retired_ids)

    if getattr(session, "_stockagent_invoke_guard_installed", False):
        return

    orig_handler = session.handle_invoke_method_results

    def _safe_handle_invoke_method_results(
        control_id: int,
        call_id: str,
        result: Any,
        error: str | None,
    ) -> Any:
        index = getattr(session, "index", None)
        en_indice = isinstance(index, dict) or (index is not None and hasattr(index, "__contains__"))
        if control_id in ids_sesion and (not en_indice or control_id not in index):
            logger.info(
                "Ignorando respuesta tardía de FilePicker retirado (control_id=%s, call_id=%s).",
                control_id,
                call_id,
            )
            method_calls = getattr(session, "_Session__method_calls", None)
            method_results = getattr(session, "_Session__method_call_results", None)
            if isinstance(method_calls, dict) and isinstance(method_results, dict):
                evt = method_calls.pop(call_id, None)
                if evt is not None:
                    method_results[evt] = (None, None)
                    evt.set()
            return None
        return orig_handler(control_id, call_id, result, error)

    session.handle_invoke_method_results = _safe_handle_invoke_method_results
    session._stockagent_invoke_guard_installed = True

_MAGIC_BYTES_EXT: dict[str, tuple[bytes, ...]] = {
    "pdf": (b"%PDF-",),
    "xlsx": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    "docx": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    "zip": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    "xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", b"PK\x03\x04"),
}


def _validar_magic_bytes(ext: str, cabecera: bytes) -> bool:
    """Verifica firmas binarias (magic bytes) para los formatos documentales soportados."""
    firmas = _MAGIC_BYTES_EXT.get(ext.lstrip(".").lower())
    if not firmas:
        return True
    if not cabecera:
        return False
    return any(cabecera.startswith(f) for f in firmas)


def _reservar_destino_exclusivo(carpeta_destino: Path, stem: str, suffix: str) -> Path:
    """Reserva atómicamente una ruta sin sobrescribir archivos previos usando modo exclusivo 'xb'."""
    candidato = resolver_ruta_confinada(carpeta_destino, f"{stem}{suffix}")
    contador = 1
    while True:
        try:
            with open(candidato, "xb"):
                pass
            return candidato
        except FileExistsError:
            candidato = resolver_ruta_confinada(carpeta_destino, f"{stem}_{contador}{suffix}")
            contador += 1


def _esta_indexado_en_sesion_flet(page: Any, control: Any) -> bool:
    """Verifica si `control` sigue montado en `page.session.index` para sesiones Flet reales."""
    if not isinstance(page, ft.Page):
        return True
    session = getattr(page, "session", None)
    index = getattr(session, "index", None) if session is not None else None
    if index is None or not hasattr(index, "get"):
        return True
    # Antes del primer page_patch inicial, session.index solo contiene el Page raíz.
    try:
        if len(index) <= 1:
            return True
    except TypeError:
        return True
    ctrl_id = getattr(control, "_i", None)
    if not isinstance(ctrl_id, int):
        return False
    return index.get(ctrl_id) is control


def _es_error_picker_recuperable(error: Exception) -> bool:
    """Detecta fallos de FilePicker desincronizado/desmontado que se corrigen recreándolo."""
    msg = str(error).lower()
    return any(tok in msg for tok in _ERRORES_PICKER_RECUPERABLES)


def _guardar_item_seleccionado(
    item: Any,
    carpeta_destino: Path,
    ext_limpias: list[str],
    max_subida_bytes: int,
    notify_fn: Callable[[str], None],
) -> tuple[str, Path | str]:
    """Valida extensión, tamaño y firma binaria de un archivo seleccionado y lo persiste."""
    nombre_orig = Path(str(item.name or "")).name
    suffix_orig = Path(nombre_orig).suffix
    ext_item = suffix_orig.lstrip(".").lower()
    stem_limpio = sanitizar_componente_archivo(Path(nombre_orig).stem, fallback="archivo")
    suffix_limpio = (
        f".{sanitizar_componente_archivo(suffix_orig.lstrip('.'), fallback=ext_item)}"
        if ext_item
        else ""
    )
    nombre_limpio = f"{stem_limpio}{suffix_limpio}"
    if ext_limpias and ext_item not in ext_limpias:
        return ("rechazado", nombre_orig or nombre_limpio)

    tiene_bytes = item.bytes is not None and len(item.bytes) > 0
    origen_path = Path(item.path) if item.path else None
    if tiene_bytes:
        peso_bytes = len(item.bytes)
        cabecera = bytes(item.bytes[:16])
    elif origen_path and origen_path.exists():
        peso_bytes = origen_path.stat().st_size
        with open(origen_path, "rb") as fh_head:
            cabecera = fh_head.read(16)
    else:
        return ("sin_contenido", nombre_orig or nombre_limpio)

    if peso_bytes > max_subida_bytes:
        notify_fn(
            f"El archivo '{nombre_limpio}' ({peso_bytes // (1024 * 1024)} MB) supera el límite máximo de 25 MB."
        )
        return ("excede_tamano", nombre_limpio)

    if ext_item in _MAGIC_BYTES_EXT and not _validar_magic_bytes(ext_item, cabecera):
        return ("rechazado", nombre_orig or nombre_limpio)

    if tiene_bytes:
        destino = _reservar_destino_exclusivo(carpeta_destino, stem_limpio, suffix_limpio)
        destino.write_bytes(item.bytes)
        return ("ok", destino)

    destino_directo = resolver_ruta_confinada(carpeta_destino, nombre_limpio)
    if origen_path and origen_path.resolve() == destino_directo.resolve():
        return ("ok", destino_directo)
    destino = _reservar_destino_exclusivo(carpeta_destino, stem_limpio, suffix_limpio)
    shutil.copy2(origen_path, destino)  # type: ignore[arg-type]
    return ("ok", destino)


class FileTransferService:
    """Gestiona el servicio FilePicker de Flet 1.0 y las operaciones de carga y descarga."""

    def __init__(
        self,
        host: Any,
        notify_fn: Callable[[str], None] | None = None,
        on_files_saved: Callable[[], None] | None = None,
    ) -> None:
        self._host = host
        self._notify_fn = notify_fn
        self._on_files_saved = on_files_saved
        self._pick_en_curso: bool = False
        self._pick_seq: int = 0
        self._retired_picker_ids: set[int] = set()
        self._ultimo_picker_recreado: bool = False

    def resetear_estado_picker(self) -> None:
        """Limpia estado pendiente y recrea el FilePicker tras reconexión (F5 / microcorte)."""
        self._pick_en_curso = False
        self._pick_seq += 1
        self.asegurar_file_picker(forzar_recrear=True)

    def _notificar(self, mensaje: str) -> None:
        fn = self._notify_fn or getattr(self._host, "notificar", None)
        if callable(fn):
            fn(mensaje)

    def _notificar_guardado(self) -> None:
        if callable(self._on_files_saved):
            self._on_files_saved()
            return
        act = getattr(self._host, "actualizar_estado", None)
        if callable(act):
            act()
        sync = getattr(self._host, "sincronizar_sesiones", None)
        if callable(sync):
            sync()

    def _remover_picker_anterior(self, page: Any, reg: Any, fp_actual: Any) -> None:
        """Desvincula un FilePicker previo sin corromper el lock interno de ServiceRegistry."""
        ctrl_id = getattr(fp_actual, "_i", None)
        if isinstance(ctrl_id, int):
            self._retired_picker_ids.add(ctrl_id)
            _instalar_guardia_resultados_invoke_sesion(page, self._retired_picker_ids)
        if hasattr(page, "overlay") and page.overlay is not None:
            try:
                page.overlay = [c for c in page.overlay if c is not fp_actual]
            except Exception:
                pass
        if hasattr(page, "services") and page.services is not None:
            try:
                page.services[:] = [s for s in page.services if s is not fp_actual]
            except Exception:
                try:
                    page.services = [s for s in page.services if s is not fp_actual]
                except Exception:
                    pass
        if reg is not None and hasattr(reg, "_services"):
            lock = getattr(reg, "_lock", None)
            try:
                if lock is not None:
                    with lock:
                        reg._services = [s for s in reg._services if s is not fp_actual]
                else:
                    reg._services = [s for s in reg._services if s is not fp_actual]
            except Exception:
                pass

    def _crear_file_picker_en_contexto(self, page: Any) -> ft.FilePicker:
        """Instancia un FilePicker con el contexto de página activo para auto-registro en Flet 1.0."""
        if isinstance(page, ft.Page):
            try:
                from flet.controls.context import _context_page

                token = _context_page.set(page)
                try:
                    return ft.FilePicker()
                finally:
                    _context_page.reset(token)
            except Exception:
                pass
        return ft.FilePicker()

    def asegurar_file_picker(self, forzar_recrear: bool = False) -> None:
        """Asegura que FilePicker esté montado y sincronizado en ServiceRegistry sin corromper su padre."""
        page = self._host.page
        reg = getattr(page, "_services", None)
        es_service_registry = type(reg).__name__ == "ServiceRegistry"
        fp_actual = getattr(self._host, "file_picker", None)

        necesita_recrear = bool(forzar_recrear or fp_actual is None)
        if not necesita_recrear and es_service_registry and isinstance(page, ft.Page):
            en_registro = hasattr(reg, "_services") and any(s is fp_actual for s in reg._services)
            en_sesion = _esta_indexado_en_sesion_flet(page, fp_actual)
            if not en_registro or not en_sesion:
                logger.info("FilePicker desincronizado de la sesión Flet; recreando instancia limpia.")
                necesita_recrear = True

        self._ultimo_picker_recreado = necesita_recrear
        if isinstance(page, ft.Page):
            _instalar_guardia_resultados_invoke_sesion(page, self._retired_picker_ids)

        if necesita_recrear:
            if fp_actual is not None:
                self._remover_picker_anterior(page, reg, fp_actual)
            self._host.file_picker = self._crear_file_picker_en_contexto(page)

        fp = self._host.file_picker
        # En Flet 1.0 FilePicker es un Servicio no visual: mantenerlo fuera de overlay.
        if hasattr(page, "overlay") and page.overlay is not None:
            while fp in page.overlay:
                page.overlay.remove(fp)

        # Mantener referencia fuerte en page.services (View.services tiene skip=True, no duplica
        # serialización, pero protege contra unregister_services() en Python 3.11).
        if hasattr(page, "services") and page.services is not None:
            if not any(s is fp for s in page.services):
                page.services.append(fp)

        if es_service_registry:
            if getattr(reg, "parent", None) is None and isinstance(page, ft.Page):
                try:
                    reg._parent = weakref.ref(page)
                except Exception:
                    pass
            if hasattr(reg, "_services") and not any(s is fp for s in reg._services):
                try:
                    reg.register_service(fp)
                except Exception:
                    pass
        elif getattr(fp, "parent", None) is not page:
            # Solo asignar _parent manual en mocks/entornos sin ServiceRegistry real.
            try:
                fp._parent = weakref.ref(page)
            except Exception:
                pass

    async def descargar_archivo_navegador(self, ruta: Path) -> None:
        """Envía el contenido de un archivo local al navegador mediante FilePicker.save_file."""
        try:
            self.asegurar_file_picker()
            contenido_bytes = ruta.read_bytes()
            await self._host.file_picker.save_file(
                dialog_title=f"Guardar {ruta.name}",
                file_name=ruta.name,
                src_bytes=contenido_bytes,
            )
        except Exception as error:
            logger.warning("Error al descargar archivo en navegador: %s", error)
            self._notificar(f"No se pudo descargar el archivo en el navegador:\n{error}")

    async def _invocar_pick_files_con_recuperacion(
        self,
        titulo: str,
        *,
        allow_multiple: bool = True,
    ) -> list[Any]:
        """Invoca FilePicker.pick_files con timeout acotado y autorrecuperación ante estado atascado."""
        recrear_por_atasco = self._pick_en_curso
        self._pick_seq += 1
        mi_seq = self._pick_seq
        self._pick_en_curso = True
        try:
            if recrear_por_atasco:
                logger.warning(
                    "Selector de archivos previo quedó pendiente; recreando FilePicker antes de reabrir."
                )
            self.asegurar_file_picker(forzar_recrear=recrear_por_atasco)
            if self._ultimo_picker_recreado and isinstance(getattr(self._host, "page", None), ft.Page):
                await asyncio.sleep(0.05)

            for intento in range(2):
                try:
                    return list(
                        await asyncio.wait_for(
                            self._host.file_picker.pick_files(
                                dialog_title=titulo,
                                file_type=ft.FilePickerFileType.ANY,
                                allowed_extensions=None,
                                allow_multiple=allow_multiple,
                                with_data=True,
                                cancel_upload_on_window_blur=False,
                            ),
                            timeout=_PICK_FILES_TIMEOUT_S,
                        )
                        or []
                    )
                except TimeoutError:
                    if self._pick_seq == mi_seq:
                        logger.warning("Timeout esperando respuesta de FilePicker; reiniciando instancia.")
                        self.asegurar_file_picker(forzar_recrear=True)
                    return []
                except Exception as error:
                    if self._pick_seq != mi_seq:
                        return []
                    if intento == 0 and _es_error_picker_recuperable(error):
                        logger.warning(
                            "FilePicker desincronizado (%s); recreando instancia y reintentando.",
                            error,
                        )
                        self.asegurar_file_picker(forzar_recrear=True)
                        if self._ultimo_picker_recreado and isinstance(
                            getattr(self._host, "page", None), ft.Page
                        ):
                            await asyncio.sleep(0.05)
                        continue
                    raise
            return []
        finally:
            if self._pick_seq == mi_seq:
                self._pick_en_curso = False

    async def subir_archivos_desde_pc(
        self,
        carpeta_destino: Path,
        extensiones: list[str],
        titulo: str = "Seleccionar archivo(s) desde esta PC",
        al_terminar: Callable[[list[Path]], None] | None = None,
        notificar_cambio_estado: bool = True,
        allow_multiple: bool = True,
    ) -> list[Path]:
        """Abre el selector del sistema/navegador y guarda archivos válidos en destino."""
        try:
            ext_limpias: list[str] = []
            for ext in extensiones:
                e = ext.lstrip(".").lower()
                if e not in ext_limpias:
                    ext_limpias.append(e)
            seleccionados = await self._invocar_pick_files_con_recuperacion(
                titulo, allow_multiple=allow_multiple
            )
        except Exception as error:
            logger.warning("Error al abrir selector de archivos: %s", error)
            self.asegurar_file_picker(forzar_recrear=True)
            self._notificar(f"Error al abrir el selector de archivos:\n{error}")
            return []

        if not seleccionados:
            return []

        carpeta_destino.mkdir(parents=True, exist_ok=True)
        guardados: list[Path] = []
        rechazados: list[str] = []
        sin_contenido: list[str] = []
        max_subida_bytes = 25 * 1024 * 1024  # 25 MB
        try:
            for item in seleccionados:
                estado, valor = _guardar_item_seleccionado(
                    item, carpeta_destino, ext_limpias, max_subida_bytes, self._notificar
                )
                if estado == "ok" and isinstance(valor, Path):
                    guardados.append(valor)
                elif estado == "rechazado":
                    rechazados.append(str(valor))
                elif estado == "sin_contenido":
                    sin_contenido.append(str(valor))
        except Exception as error:
            logger.warning("Error al guardar el archivo subido: %s", error, exc_info=True)
            self._notificar(f"Error al guardar el archivo subido:\n{error}")
            return []

        if sin_contenido and not guardados:
            logger.warning("Archivo(s) seleccionados sin datos ni ruta accesible: %s", sin_contenido)
            self._notificar(
                f"No se pudieron leer los datos del archivo seleccionado ({', '.join(sin_contenido)}). "
                "Intenta adjuntarlo nuevamente."
            )
            return []

        if rechazados and not guardados:
            formatos_str = ", ".join(f".{x}" for x in ext_limpias)
            self._notificar(
                f"El archivo seleccionado ({', '.join(rechazados)}) no tiene un formato permitido ({formatos_str})."
            )
            return []

        if guardados:
            if al_terminar is not None:
                al_terminar(guardados)
            if notificar_cambio_estado:
                self._notificar_guardado()
        return guardados
