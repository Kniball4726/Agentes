# Desacoplamiento y Compilación del Cliente Móvil (StockAgent Mobile)

Este documento detalla la arquitectura desacoplada y los controles de seguridad del cliente móvil Flutter respecto al servidor Python/FastAPI/Flet de **StockAgent**.

---

## 🏗️ 1. Filosofía de Arquitectura Desacoplada y Segura

El cliente móvil está diseñado para operar de forma 100% independiente:
* **Protocolo:** Comunicación exclusivamente vía REST API (`/api/v1/`) sobre **HTTPS por defecto** con **Certificate Pinning (TOFU)** (`lib/services/tls_pinning_service.dart`) y prevención de downgrade silencioso a HTTP.
* **Almacenamiento Cifrado y Aislado:** El token Bearer se cifra en hardware mediante `AndroidKeyStore` (`AES/GCM/NoPadding` en `MainActivity.kt`), mientras que los borradores de inventario, caché de nombres y colas offline de despacho se aíslan por usuario (`username`).
* **Endurecimiento Nativo Android/iOS:**
  * `android:allowBackup="false"` y `networkSecurityConfig` (`cleartextTrafficPermitted="false"` por defecto).
  * `FileProvider` restringido exclusivamente a subdirectorios `cacheDir/updates/` y `cacheDir/picker_uploads/`.
  * Verificación de integridad `SHA-256` y `packageName` antes de instalar actualizaciones OTA.
  * `NSAllowsArbitraryLoads = false` y `NSAllowsLocalNetworking = true` en iOS (`Info.plist`).

---

## 🚀 2. Exportación Automática

Para extraer la aplicación a una carpeta independiente, ejecuta el script ubicado en `scripts\build\`:

```cmd
scripts\build\exportar_stockagent_mobile.bat
```

Por defecto, esto copiará todo el código a `..\StockAgent_Mobile`, excluyendo carpetas pesadas de compilación (`build/`, `.dart_tool/`, `.gradle/`).

---

## 📦 3. Compilación de la Aplicación Android (APK)

1. **Instalar dependencias:**
   ```bash
   flutter pub get
   ```
2. **Compilar APK de producción (con R8 / ProGuard y soporte de `key.properties`):**
   ```bash
   flutter build apk --release
   ```
   O ejecuta directamente `stockagent_mobile\compilar_apk.bat`, que además genera `dist_movil\version.json` incluyendo el hash `sha256` del binario compilado.

---

## ⚡ 4. Terminal Lector Operativo, Colas Offline FIFO y Ergonomía en Depósito (Feature `024`)

* **Hub Filtrado por Rol (SoD) y Objetivos Táctiles `>= 48dp`:**
  `ScannerHomeScreen` presenta únicamente los modos lectores habilitados para el perfil autenticado, retirando las vistas administrativas/OMS densas (que permanecen en Web/Escritorio):
  * **Control Guiado Mercado Full e Ingreso de Fábrica (`picker`, `operador`, `administrador`):** `GuidedPlanScreen` consume `/api/v1/escaner/planes/{full|fabrica}` conservando en móvil la verificación por checklist contra planes activos/pendientes con barra de progreso, escaneo por barcode/SKU, ajuste fino y cierre parcial o final.
  * **5 modos de escaneo de stock (`administrador`, `operador`, `picker`):** *Carga de Productos* (`+ Stock` por unidad o lotes `1/12/24/36/48/60`, trigger FIFO de backorders y asociación de código de barras para `operador`/`administrador`), *Mercado Libre* (`- Stock`), *Mercado Full* (`- Stock`), *Entrada Rápida* (`+ Stock` + motivo obligatorio + pistoleo continuo) y *Salida Rápida* (`- Stock` + motivo obligatorio + alerta de quiebre).
  * **Despacho QR (`despachador`, `operador`, `administrador`):** Lector dedicado en muelle (`DispatchQrScreen`) sobre `/api/v1/despacho/escanear*` con verificación bulto por bulto.
  * **Ver Stock (`administrador`, `operador`, `picker`, `despachador`, `consulta`):** Consulta rápida de solo lectura por código de barras o SKU (`StockLookupScreen`).
  * **`master`:** Bloqueado en el terminal lector móvil por segregación de funciones (SoD).
* **Colas FIFO, Idempotencia (`client_tx_id`) y Auto-Sync Offline:**
  * Las ráfagas de lectura con pistola láser HID se encolan en memoria en orden FIFO sin descartar disparos mientras se resuelve el producto.
  * Ante pérdidas de Wi-Fi, tanto las operaciones de `/api/v1/escaner/*` (`scanner_offline_queue_<username>`) como las de Despacho QR se guardan en disco aisladas por usuario y se sincronizan automáticamente al reconectar con identificador `client_tx_id` anti-duplicados.
* **Modo Claro Alto Contraste y Modo Lector Láser:**
  Alternables desde el menú superior para operar bajo luz solar directa o con colectores físicos sin teclado virtual en pantalla.
