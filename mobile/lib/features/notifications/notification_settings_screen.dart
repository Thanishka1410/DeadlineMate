import 'package:deadlinemate_ai/core/services/notification_service.dart';
import 'package:deadlinemate_ai/features/settings/settings_provider.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class NotificationSettingsScreen extends StatelessWidget {
  const NotificationSettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<SettingsProvider>();
    final tasks = context.read<TasksProvider>();

    return Scaffold(
      appBar: AppBar(title: const Text('Notification Settings')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Column(
              children: [
                SwitchListTile(
                  title: const Text('3 Days Before Deadline'),
                  subtitle: const Text('Early heads-up for large assignments'),
                  value: settings.notifyThreeDaysBefore,
                  onChanged: (v) =>
                      settings.updateNotificationPrefs(threeDays: v),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  title: const Text('1 Day Before Deadline'),
                  subtitle: const Text('24-hour reminder prior to due date'),
                  value: settings.notifyOneDayBefore,
                  onChanged: (v) => settings.updateNotificationPrefs(oneDay: v),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  title: const Text('On Deadline Day'),
                  subtitle: const Text('Morning reminder on the due date'),
                  value: settings.notifyDeadlineDay,
                  onChanged: (v) =>
                      settings.updateNotificationPrefs(deadlineDay: v),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  title: const Text('Overdue Alerts'),
                  subtitle: const Text('Follow-up nudge for missed deadlines'),
                  value: settings.notifyOverdue,
                  onChanged: (v) =>
                      settings.updateNotificationPrefs(overdue: v),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          FilledButton.icon(
            onPressed: () async {
              final svc = LocalNotificationService();
              await svc.rescheduleAll(tasks.allTasks, settings);
              if (!context.mounted) return;
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(
                  content: Text('Rescheduled local reminders for all active tasks.'),
                ),
              );
            },
            icon: const Icon(Icons.notifications_active_outlined),
            label: const Text('Reschedule All Reminders Now'),
          ),
          const SizedBox(height: 14),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(
                'Android Delivery Notes: Reminders use flutter_local_notifications with '
                'inexactAllowWhileIdle scheduling by default to avoid strict Android 12+ exact-alarm '
                'restrictions. For reliable background delivery when the app is closed, disable '
                'aggressive battery optimization for DeadlineMate AI in Android Settings.',
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
