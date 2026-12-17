import 'package:deadlinemate_ai/core/services/api_client.dart';
import 'package:deadlinemate_ai/core/services/local_storage_service.dart';
import 'package:deadlinemate_ai/core/theme/app_theme.dart';
import 'package:deadlinemate_ai/features/ai_assistant/assistant_provider.dart';
import 'package:deadlinemate_ai/features/dashboard/dashboard_provider.dart';
import 'package:deadlinemate_ai/features/integrations/integrations_provider.dart';
import 'package:deadlinemate_ai/features/onboarding/splash_screen.dart';
import 'package:deadlinemate_ai/features/settings/settings_provider.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final apiClient = ApiClient();
  final localStorage = LocalStorageService();

  runApp(
    MultiProvider(
      providers: [
        ChangeNotifierProvider(
          create: (_) => SettingsProvider(apiClient: apiClient),
        ),
        ChangeNotifierProvider(
          create: (_) => TasksProvider(
            apiClient: apiClient,
            localStorage: localStorage,
          ),
        ),
        ChangeNotifierProvider(
          create: (_) => DashboardProvider(apiClient: apiClient),
        ),
        ChangeNotifierProvider(
          create: (_) => AssistantProvider(apiClient: apiClient),
        ),
        ChangeNotifierProvider(
          create: (_) => IntegrationsProvider(apiClient: apiClient),
        ),
      ],
      child: const DeadlineMateApp(),
    ),
  );
}

class DeadlineMateApp extends StatelessWidget {
  const DeadlineMateApp({super.key});

  @override
  Widget build(BuildContext context) {
    final themeMode = context.watch<SettingsProvider>().themeMode;

    return MaterialApp(
      title: 'DeadlineMate AI',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme(),
      darkTheme: AppTheme.darkTheme(),
      themeMode: themeMode,
      home: const SplashScreen(),
    );
  }
}
