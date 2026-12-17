import 'package:deadlinemate_ai/features/dashboard/dashboard_provider.dart';
import 'package:deadlinemate_ai/features/integrations/document_import_screen.dart';
import 'package:deadlinemate_ai/features/integrations/integrations_provider.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class IntegrationsScreen extends StatelessWidget {
  const IntegrationsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<IntegrationsProvider>();
    final tasks = context.read<TasksProvider>();
    final dashboard = context.read<DashboardProvider>();
    final scheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(title: const Text('Integrations')),
      body: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: provider.items.length,
        separatorBuilder: (_, __) => const SizedBox(height: 12),
        itemBuilder: (context, index) {
          final item = provider.items[index];
          return Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          item.name,
                          style:
                              Theme.of(context).textTheme.titleMedium?.copyWith(
                                    fontWeight: FontWeight.w700,
                                  ),
                        ),
                      ),
                      Chip(
                        label: Text(item.statusLabel),
                        backgroundColor: scheme.secondaryContainer,
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(
                    item.description,
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                          color: scheme.onSurfaceVariant,
                        ),
                  ),
                  if (item.lastResult != null) ...[
                    const SizedBox(height: 8),
                    Text(
                      item.lastResult!,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                            color: scheme.primary,
                            fontWeight: FontWeight.w600,
                          ),
                    ),
                  ],
                  const SizedBox(height: 12),
                  Align(
                    alignment: Alignment.centerRight,
                    child: FilledButton.tonal(
                      onPressed: provider.isSyncing
                          ? null
                          : () async {
                              if (item.id == 'share_intent') {
                                Navigator.of(context).push(
                                  MaterialPageRoute(
                                    builder: (_) => const DocumentImportScreen(),
                                  ),
                                );
                                return;
                              }
                              final msg = await provider.syncProvider(item.id);
                              await tasks.loadTasks();
                              await tasks.loadPendingReviews();
                              await dashboard.loadDashboard(tasks.allTasks);
                              if (!context.mounted) return;
                              ScaffoldMessenger.of(context).showSnackBar(
                                SnackBar(content: Text(msg)),
                              );
                            },
                      child: Text(
                        item.id == 'share_intent' ? 'Open Importer' : 'Sync Now',
                      ),
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}
