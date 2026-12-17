import 'package:deadlinemate_ai/features/dashboard/dashboard_provider.dart';
import 'package:deadlinemate_ai/features/tasks/ai_review_screen.dart';
import 'package:deadlinemate_ai/features/tasks/task_details_screen.dart';
import 'package:deadlinemate_ai/features/tasks/task_form_sheet.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:deadlinemate_ai/shared/widgets/summary_stat_card.dart';
import 'package:deadlinemate_ai/shared/widgets/task_card.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class DashboardScreen extends StatelessWidget {
  final VoidCallback onNavigateToTasks;

  const DashboardScreen({super.key, required this.onNavigateToTasks});

  Future<void> _refresh(BuildContext context) async {
    final tasks = context.read<TasksProvider>();
    final dashboard = context.read<DashboardProvider>();
    await tasks.loadTasks();
    await dashboard.loadDashboard(tasks.allTasks);
  }

  @override
  Widget build(BuildContext context) {
    final dashboard = context.watch<DashboardProvider>();
    final tasksProvider = context.watch<TasksProvider>();
    final summary = dashboard.summary;
    final scheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('DeadlineMate AI'),
        actions: [
          IconButton(
            tooltip: 'AI Detected Task Review',
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const AiReviewScreen()),
              );
            },
            icon: const Icon(Icons.fact_check_outlined),
          ),
          IconButton(
            tooltip: 'Refresh',
            onPressed: () => _refresh(context),
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () async {
          final created = await showModalBottomSheet<bool>(
            context: context,
            isScrollControlled: true,
            useSafeArea: true,
            builder: (_) => const TaskFormSheet(),
          );
          if (created == true && context.mounted) {
            await dashboard.loadDashboard(tasksProvider.allTasks);
          }
        },
        icon: const Icon(Icons.add_rounded),
        label: const Text('Add Task'),
      ),
      body: RefreshIndicator(
        onRefresh: () => _refresh(context),
        child: summary == null
            ? const Center(child: CircularProgressIndicator())
            : ListView(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
                children: [
                  if (dashboard.isUsingLocalFallback)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Material(
                        color: scheme.secondaryContainer,
                        borderRadius: BorderRadius.circular(12),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 12,
                            vertical: 10,
                          ),
                          child: Row(
                            children: [
                              Icon(
                                Icons.cloud_off_rounded,
                                size: 18,
                                color: scheme.onSecondaryContainer,
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  'Offline local SQLite mode (start FastAPI backend to sync).',
                                  style: textTheme.bodySmall?.copyWith(
                                    color: scheme.onSecondaryContainer,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  Text(
                    summary.greeting,
                    style: textTheme.headlineSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    summary.currentDate,
                    style: textTheme.bodyMedium?.copyWith(
                      color: scheme.onSurfaceVariant,
                    ),
                  ),
                  const SizedBox(height: 16),
                  GridView.count(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    crossAxisCount: 2,
                    mainAxisSpacing: 10,
                    crossAxisSpacing: 10,
                    childAspectRatio: 1.55,
                    children: [
                      SummaryStatCard(
                        label: 'Pending Tasks',
                        value: '${summary.pendingCount}',
                        icon: Icons.pending_actions_rounded,
                        accentColor: scheme.primary,
                        onTap: onNavigateToTasks,
                      ),
                      SummaryStatCard(
                        label: 'Due Today',
                        value: '${summary.dueTodayCount}',
                        icon: Icons.today_rounded,
                        accentColor: const Color(0xFFD97706),
                        onTap: onNavigateToTasks,
                      ),
                      SummaryStatCard(
                        label: 'Due Tomorrow',
                        value: '${summary.dueTomorrowCount}',
                        icon: Icons.upcoming_rounded,
                        accentColor: const Color(0xFF0284C7),
                        onTap: onNavigateToTasks,
                      ),
                      SummaryStatCard(
                        label: 'Overdue',
                        value: '${summary.overdueCount}',
                        icon: Icons.warning_amber_rounded,
                        accentColor: scheme.error,
                        onTap: onNavigateToTasks,
                      ),
                      SummaryStatCard(
                        label: 'Upcoming',
                        value: '${summary.upcomingCount}',
                        icon: Icons.calendar_month_rounded,
                        accentColor: const Color(0xFF7C3AED),
                        onTap: onNavigateToTasks,
                      ),
                      SummaryStatCard(
                        label: 'Completed',
                        value: '${summary.completedCount}',
                        icon: Icons.task_alt_rounded,
                        accentColor: const Color(0xFF15803D),
                        onTap: onNavigateToTasks,
                      ),
                    ],
                  ),
                  const SizedBox(height: 20),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Weekly Productivity Overview',
                            style: textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'Tasks completed vs. due across the last 7 days',
                            style: textTheme.bodySmall?.copyWith(
                              color: scheme.onSurfaceVariant,
                            ),
                          ),
                          const SizedBox(height: 16),
                          SizedBox(
                            height: 112,
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.end,
                              mainAxisAlignment: MainAxisAlignment.spaceAround,
                              children: summary.weeklyProductivity.map((pt) {
                                final maxVal = summary.weeklyProductivity.fold<int>(
                                  1,
                                  (prev, item) => [
                                    prev,
                                    item.dueCount,
                                    item.completedCount,
                                  ].reduce((a, b) => a > b ? a : b),
                                );
                                final dueHeight = (pt.dueCount / maxVal) * 64;
                                final doneHeight =
                                    (pt.completedCount / maxVal) * 64;
                                return Column(
                                  mainAxisAlignment: MainAxisAlignment.end,
                                  children: [
                                    Row(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.end,
                                      children: [
                                        Container(
                                          width: 10,
                                          height: dueHeight.clamp(4, 64),
                                          decoration: BoxDecoration(
                                            color: scheme.primaryContainer,
                                            borderRadius:
                                                BorderRadius.circular(4),
                                          ),
                                        ),
                                        const SizedBox(width: 3),
                                        Container(
                                          width: 10,
                                          height: doneHeight.clamp(4, 64),
                                          decoration: BoxDecoration(
                                            color: scheme.primary,
                                            borderRadius:
                                                BorderRadius.circular(4),
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 8),
                                    Text(
                                      pt.label,
                                      style: textTheme.labelSmall,
                                    ),
                                  ],
                                );
                              }).toList(),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 22),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        'Urgent Deadlines',
                        style: textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      TextButton(
                        onPressed: onNavigateToTasks,
                        child: const Text('See all'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  if (summary.urgentTasks.isEmpty)
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(20),
                        child: Column(
                          children: [
                            Icon(
                              Icons.celebration_outlined,
                              size: 32,
                              color: scheme.primary,
                            ),
                            const SizedBox(height: 8),
                            const Text('No urgent deadlines right now.'),
                            const SizedBox(height: 8),
                            TextButton(
                              onPressed: () async {
                                await tasksProvider.seedDemoTasks();
                                await dashboard
                                    .loadDashboard(tasksProvider.allTasks);
                              },
                              child: const Text('Load Sample Academic Tasks'),
                            ),
                          ],
                        ),
                      ),
                    )
                  else
                    ...summary.urgentTasks.map(
                      (task) => Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: TaskCard(
                          task: task,
                          onTap: () async {
                            await Navigator.of(context).push(
                              MaterialPageRoute(
                                builder: (_) =>
                                    TaskDetailsScreen(taskId: task.id),
                              ),
                            );
                            if (context.mounted) {
                              await dashboard
                                  .loadDashboard(tasksProvider.allTasks);
                            }
                          },
                          onToggleComplete: () async {
                            await tasksProvider.toggleComplete(task);
                            if (context.mounted) {
                              await dashboard
                                  .loadDashboard(tasksProvider.allTasks);
                            }
                          },
                        ),
                      ),
                    ),
                  const SizedBox(height: 16),
                  Text(
                    'Recently Detected Tasks',
                    style: textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 8),
                  if (summary.recentDetectedTasks.isEmpty)
                    const Card(
                      child: Padding(
                        padding: EdgeInsets.all(16),
                        child: Text('No detected tasks yet.'),
                      ),
                    )
                  else
                    ...summary.recentDetectedTasks.map(
                      (task) => Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: TaskCard(
                          task: task,
                          onTap: () async {
                            await Navigator.of(context).push(
                              MaterialPageRoute(
                                builder: (_) =>
                                    TaskDetailsScreen(taskId: task.id),
                              ),
                            );
                            if (context.mounted) {
                              await dashboard
                                  .loadDashboard(tasksProvider.allTasks);
                            }
                          },
                        ),
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}
