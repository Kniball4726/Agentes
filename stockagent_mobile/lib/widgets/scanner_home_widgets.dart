import 'package:flutter/material.dart';

import '../models/auth_user.dart';
import '../models/scanner_models.dart';
import '../models/server_config.dart';
import '../theme/app_theme.dart';

/// Tarjeta principal de un modo operativo en el Hub del Terminal Lector.
class ScannerModeCard extends StatelessWidget {
  final ScannerMode mode;
  final VoidCallback onTap;

  const ScannerModeCard({
    super.key,
    required this.mode,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final color = mode.accentColor;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Ink(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: color.withValues(alpha: 0.45), width: 1.4),
            color: color.withValues(alpha: 0.08),
          ),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
          child: Row(
            children: [
              Container(
                width: 52,
                height: 52,
                decoration: BoxDecoration(
                  color: color,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(mode.icon, color: Colors.white, size: 28),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            mode.title,
                            style: const TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 8,
                            vertical: 3,
                          ),
                          decoration: BoxDecoration(
                            color: color.withValues(alpha: 0.18),
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            mode.directionBadge,
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.bold,
                              color: color,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      mode.subtitle,
                      style: const TextStyle(fontSize: 12),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 6),
              Icon(Icons.chevron_right_rounded, color: color),
            ],
          ),
        ),
      ),
    );
  }
}

/// Pantalla informativa de restricción SoD para roles exclusivamente Web/Escritorio (`master`, `logistica`).
class MasterBlockedCard extends StatelessWidget {
  final VoidCallback onLogout;
  final String role;

  const MasterBlockedCard({
    super.key,
    required this.onLogout,
    this.role = 'master',
  });

  @override
  Widget build(BuildContext context) {
    final isLogistica = role.trim().toLowerCase() == 'logistica';
    final detalle = isLogistica
        ? 'El rol LOGÍSTICA coordina asignaciones de reparto, direcciones y seguimiento GPS desde la versión Web/Escritorio y no opera la app móvil.'
        : 'El rol MASTER administra seguridad, auditoría e infraestructura desde la versión Web/Escritorio y no opera el terminal lector de depósito.';
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(
                  Icons.admin_panel_settings_outlined,
                  size: 48,
                  color: Colors.amber,
                ),
                const SizedBox(height: 12),
                const Text(
                  'Acceso restringido por segregación de funciones (SoD)',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                Text(
                  detalle,
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 16),
                SizedBox(
                  height: 48,
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppTheme.primaryRed,
                      foregroundColor: Colors.white,
                    ),
                    icon: const Icon(Icons.logout),
                    label: const Text('Cerrar Sesión'),
                    onPressed: onLogout,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Menú contextual superior del Hub (tema, modo láser, OTA, servidor y cierre de sesión).
class ScannerHomeMenuButton extends StatelessWidget {
  final AuthUser currentUser;
  final ServerConfig serverConfig;
  final bool isLightTheme;
  final bool laserMode;
  final VoidCallback onToggleTheme;
  final VoidCallback onToggleLaser;
  final VoidCallback onCheckUpdate;
  final VoidCallback onOpenConfig;
  final VoidCallback onLogout;

  const ScannerHomeMenuButton({
    super.key,
    required this.currentUser,
    required this.serverConfig,
    required this.isLightTheme,
    required this.laserMode,
    required this.onToggleTheme,
    required this.onToggleLaser,
    required this.onCheckUpdate,
    required this.onOpenConfig,
    required this.onLogout,
  });

  @override
  Widget build(BuildContext context) {
    return PopupMenuButton<String>(
      icon: const Icon(Icons.more_vert),
      onSelected: (val) {
        if (val == 'theme') onToggleTheme();
        if (val == 'laser') onToggleLaser();
        if (val == 'update') onCheckUpdate();
        if (val == 'config') onOpenConfig();
        if (val == 'logout') onLogout();
      },
      itemBuilder: (context) => [
        PopupMenuItem(
          enabled: false,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                currentUser.nombre,
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
              Text(
                'Rol: ${currentUser.role.toUpperCase()}',
                style: const TextStyle(fontSize: 11),
              ),
              Text(
                'PC: ${serverConfig.host}:${serverConfig.port}',
                style: const TextStyle(fontSize: 10),
              ),
            ],
          ),
        ),
        const PopupMenuDivider(),
        PopupMenuItem(
          value: 'theme',
          child: Text(
            isLightTheme
                ? 'Modo Oscuro Depósito'
                : 'Modo Claro Alto Contraste',
          ),
        ),
        PopupMenuItem(
          value: 'laser',
          child: Text(
            laserMode ? 'Activar Teclado Virtual' : 'Modo Lector Láser',
          ),
        ),
        const PopupMenuItem(
          value: 'update',
          child: Text('Buscar Actualización APK'),
        ),
        const PopupMenuItem(
          value: 'config',
          child: Text('Ajustes de Servidor'),
        ),
        const PopupMenuItem(
          value: 'logout',
          child: Text(
            'Cerrar Sesión',
            style: TextStyle(color: Colors.redAccent),
          ),
        ),
      ],
    );
  }
}
