import 'package:deadlinemate_ai/core/services/notification_service.dart';
import 'package:deadlinemate_ai/core/services/share_intent_service.dart';
import 'package:deadlinemate_ai/features/ai_assistant/assistant_screen.dart';
import 'package:deadlinemate_ai/features/dashboard/dashboard_screen.dart';
import 'package:deadlinemate_ai/features/integrations/document_import_screen.dart';
import 'package:deadlinemate_ai/features/settings/settings_provider.dart';
import 'package:deadlinemate_ai/features/settings/settings_screen.dart';
import 'package:deadlinemate_ai/features/tasks/all_tasks_screen.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class AppShell extends StatefulWidget {
  const AppShell({super.key});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _selectedIndex = 0;
  ShareIntentService? _shareIntentService;
  final LocalNotificationService _notificationService =
      LocalNotificationService();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final tasksProvider = context.read<TasksProvider>();
      final settingsProvider = context.read<SettingsProvider>();

      await _notificationService.rescheduleAll(
        tasksProvider.allTasks,
        settingsProvider,
      );

      _shareIntentService = ShareIntentService(apiClient: tasksProvider.apiClient);
      _shareIntentService!.startListening((payload) {
        if (!mounted) return;
        Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => DocumentImportScreen(initialShare: payload),
          ),
        );
      });
    });
  }

  @override
  void dispose() {
    _shareIntentService?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final screens = [
      DashboardScreen(
        onNavigateToTasks: () => setState(() => _selectedIndex = 1),
      ),
      const AllTasksScreen(),
      const AssistantScreen(),
      const SettingsScreen(),
    ];

    return Scaffold(
      body: IndexedStack(
        index: _selectedIndex,
        children: screens,
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex,
        onDestinationSelected: (idx) => setState(() => _selectedIndex = idx),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.home_outlined),
            selectedIcon: Icon(Icons.home_rounded),
            label: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.checklist_outlined),
            selectedIcon: Icon(Icons.checklist_rounded),
            label: 'Tasks',
          ),
          NavigationDestination(
            icon: Icon(Icons.auto_awesome_outlined),
            selectedIcon: Icon(Icons.auto_awesome_rounded),
            label: 'AI Assistant',
          ),
          NavigationDestination(
            icon: Icon(Icons.settings_outlined),
            selectedIcon: Icon(Icons.settings_rounded),
            label: 'Settings',
          ),
        ],
      ),
    );
  }
}
