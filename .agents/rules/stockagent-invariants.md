---
description: Invariantes técnicos, de seguridad y de testing obligatorios para cambios en StockAgent.
---

# Invariantes Técnicos de StockAgent

Estas reglas complementan [`specs/constitution.md`](../../specs/constitution.md) y aplican a todo cambio de código:

## Persistencia y Stock
- Abrir toda conexión SQLite con `sqlite_connection` (`src/core/sqlite_utils.py`); no usar `sqlite3.connect()` crudo sin gestor determinista.
- No aplicar la regla `SIM118` sobre `sqlite3.Row` (`"col" in row` busca valores, no nombres de columna; usar `row.keys()`).
- Preservar la semántica de stock: *Desarmar* restituye stock y registra auditoría; *Eliminar* administrativo no duplica restitución. Respetar reservas (`v_stock_disponible`) y consumo FEFO cuando aplique.
- Sincronizar cambios de catálogo/stock de forma compatible con `Productos.xlsx` y `src/inventory/`.

## Seguridad e IAM / SoD
- Verificar rol y autorización en el backend/API (`src/api/deps.py`, `src/auth/`), jamás depender únicamente de ocultar botones en la UI.
- Mantener la segregación de `master` (`Auditoria`): no darle acciones operativas de pedidos/stock ni permitir que otros roles modifiquen cuentas `master` o lean la auditoría forense exclusiva.
- Nunca escribir contraseñas, API keys ni tokens OAuth/SMTP/Telegram en texto plano; usar `src/secretos.py` y `src/auth/password.py`.
- Toda entrada externa (PDF/XLSX/DOCX/CSV/webhooks/rutas) debe pasar por `safe_loader.py`, `sanitize_utils.py`, `security_utils.py` y `network_security.py`.

## Arquitectura y Mantenibilidad
- Respetar el grafo acíclico: `src/core/` no importa de `src/products/`, `src/orders/`, `src/ui/` ni `src/api/`.
- Preferir composición con `Protocol` (`protocols.py`) y `DelegadoAtributo` antes que agregar lógica a archivos fachada o `src/flet_gui.py`.
- Usar excepciones tipadas de `src/core/exceptions.py`; nunca usar `except Exception: pass` en backend/core/datos.
- Resolver rutas con `src/core/environment.py` y `src/paths.py` para preservar el aislamiento entre Producción (`data/`, `Descuentos/`) y QA Sandbox (`data_qa/`, `Descuentos_QA/`).

## Testing y CI
- Los tests deben ser herméticos (usar `tmp_path`, mocks o fixtures) y nunca tocar datos reales en `data/` o `Descuentos/`.
- Mantener compatibilidad con Python 3.11+ (`pyproject.toml`) y con la suite existente (`tests/test_sqlite_closing.py`, `tests/test_ci_and_lockfile.py`, `tests/test_modular_refactoring.py`, tests de fases de seguridad).
