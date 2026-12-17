import 'package:deadlinemate_ai/features/dashboard/dashboard_provider.dart';
import 'package:deadlinemate_ai/features/settings/settings_provider.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:deadlinemate_ai/shared/widgets/app_shell.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final PageController _controller = PageController();
  int _pageIndex = 0;

  static const _slides = [
    (
      icon: Icons.auto_awesome_rounded,
      title: 'Capture Deadlines Automatically',
      subtitle:
          'Detect assignments, exams, lab records, and seminars from announcements without manual entry.',
    ),
    (
      icon: Icons.hub_rounded,
      title: 'All Sources, One Unified View',
      subtitle:
          'Designed for Gmail, Google Classroom, WhatsApp shares, PDFs, and screenshots with smart deduplication.',
    ),
    (
      icon: Icons.notifications_active_rounded,
      title: 'Stay Ahead Without Stress',
      subtitle:
          'Prioritized home dashboard, timely reminders, and an AI assistant grounded in your real task database.',
    ),
  ];

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _finish({required bool seedDemo}) async {
    final settings = context.read<SettingsProvider>();
    final tasks = context.read<TasksProvider>();
    final dashboard = context.read<DashboardProvider>();

    if (seedDemo) {
      await tasks.seedDemoTasks();
      await dashboard.loadDashboard(tasks.allTasks);
    }
    await settings.completeOnboarding();
    if (!mounted) return;
    Navigator.of(context).pushReplacement(
      MaterialPageRoute(builder: (_) => const AppShell()),
    );
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final isLast = _pageIndex == _slides.length - 1;

    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(
                  onPressed: () => _finish(seedDemo: false),
                  child: const Text('Skip'),
                ),
              ),
              Expanded(
                child: PageView.builder(
                  controller: _controller,
                  onPageChanged: (idx) => setState(() => _pageIndex = idx),
                  itemCount: _slides.length,
                  itemBuilder: (context, index) {
                    final slide = _slides[index];
                    return Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Container(
                          width: 96,
                          height: 96,
                          decoration: BoxDecoration(
                            color: scheme.primaryContainer,
                            borderRadius: BorderRadius.circular(28),
                          ),
                          child: Icon(
                            slide.icon,
                            size: 48,
                            color: scheme.onPrimaryContainer,
                          ),
                        ),
                        const SizedBox(height: 32),
                        Text(
                          slide.title,
                          textAlign: TextAlign.center,
                          style: Theme.of(context)
                              .textTheme
                              .headlineSmall
                              ?.copyWith(fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 12),
                        Text(
                          slide.subtitle,
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                                color: scheme.onSurfaceVariant,
                              ),
                        ),
                      ],
                    );
                  },
                ),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(
                  _slides.length,
                  (idx) => AnimatedContainer(
                    duration: const Duration(milliseconds: 220),
                    margin: const EdgeInsets.symmetric(horizontal: 4),
                    width: _pageIndex == idx ? 24 : 8,
                    height: 8,
                    decoration: BoxDecoration(
                      color: _pageIndex == idx
                          ? scheme.primary
                          : scheme.outlineVariant,
                      borderRadius: BorderRadius.circular(4),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 24),
              if (isLast) ...[
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: () => _finish(seedDemo: true),
                    child: const Text('Get Started with Sample Tasks'),
                  ),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton(
                    onPressed: () => _finish(seedDemo: false),
                    child: const Text('Start with Empty Workspace'),
                  ),
                ),
              ] else
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: () => _controller.nextPage(
                      duration: const Duration(milliseconds: 280),
                      curve: Curves.easeOut,
                    ),
                    child: const Text('Next'),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
