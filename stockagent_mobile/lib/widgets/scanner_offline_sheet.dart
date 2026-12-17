import 'package:flutter/material.dart';

import '../models/scanner_models.dart';

/// Hoja modal para visualizar y sincronizar operaciones guardadas en la cola offline FIFO.
class ScannerOfflineSheet extends StatelessWidget {
  final List<ScannerOfflineJob> jobs;
  final bool syncing;
  final VoidCallback onSyncNow;

  const ScannerOfflineSheet({
    super.key,
    required this.jobs,
    required this.syncing,
    required this.onSyncNow,
  });

  static Future<void> show(
    BuildContext context, {
    required List<ScannerOfflineJob> jobs,
    required bool syncing,
    required VoidCallback onSyncNow,
  }) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => ScannerOfflineSheet(
        jobs: jobs,
        syncing: syncing,
        onSyncNow: onSyncNow,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                const Icon(Icons.cloud_upload_outlined),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Cola Offline Pendiente (${jobs.length})',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.bold,
                        ),
                  ),
                ),
                IconButton(
                  constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                  icon: const Icon(Icons.close),
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ],
            ),
            const SizedBox(height: 8),
            if (jobs.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 20),
                child: Text(
                  'No hay operaciones pendientes de sincronización.',
                  textAlign: TextAlign.center,
                ),
              )
            else
              ConstrainedBox(
                constraints: const BoxConstraints(maxHeight: 280),
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: jobs.length,
                  separatorBuilder: (context, index) => const Divider(height: 1),
                  itemBuilder: (ctx, i) {
                    final job = jobs[i];
                    return ListTile(
                      dense: true,
                      leading: CircleAvatar(
                        backgroundColor:
                            job.mode.accentColor.withValues(alpha: 0.18),
                        child: Icon(
                          job.mode.icon,
                          color: job.mode.accentColor,
                          size: 18,
                        ),
                      ),
                      title: Text(
                        '${job.mode.title} · ${job.totalUnits} u.',
                        style: const TextStyle(fontWeight: FontWeight.w600),
                      ),
                      subtitle: Text(
                        job.motivo.isNotEmpty
                            ? '${job.motivo} · ${job.items.length} SKU'
                            : '${job.items.length} SKU · TX ${job.clientTxId.substring(0, job.clientTxId.length > 14 ? 14 : job.clientTxId.length)}',
                      ),
                    );
                  },
                ),
              ),
            const SizedBox(height: 12),
            SizedBox(
              height: 48,
              child: ElevatedButton.icon(
                onPressed: (jobs.isEmpty || syncing)
                    ? null
                    : () {
                        Navigator.of(context).pop();
                        onSyncNow();
                      },
                icon: syncing
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.sync),
                label: Text(
                  syncing ? 'Sincronizando...' : 'Sincronizar Cola Ahora',
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
