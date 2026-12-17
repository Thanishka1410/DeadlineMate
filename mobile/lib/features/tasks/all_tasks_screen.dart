import 'package:deadlinemate_ai/core/constants/app_constants.dart';
import 'package:deadlinemate_ai/features/dashboard/dashboard_provider.dart';
import 'package:deadlinemate_ai/features/tasks/task_details_screen.dart';
import 'package:deadlinemate_ai/features/tasks/task_form_sheet.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:deadlinemate_ai/shared/widgets/task_card.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class AllTasksScreen extends StatelessWidget {
  const AllTasksScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final tasksProvider = context.watch<TasksProvider>();
    final dashboardProvider = context.read<DashboardProvider>();
    final tasks = tasksProvider.tasks;

    return Scaffold(
      appBar: AppBar(
        title: const Text('All Tasks'),
        actions: [
          if (tasksProvider.selectedStatus != null ||
              tasksProvider.selectedCategory != null ||
              tasksProvider.searchQuery.isNotEmpty)
            TextButton(
              onPressed: tasksProvider.clearFilters,
              child: const Text('Clear'),
            ),
        ],
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: () async {
          final created = await showModalBottomSheet<bool>(
            context: context,
            isScrollControlled: true,
            useSafeArea: true,
            builder: (_) => const TaskFormSheet(),
          );
          if (created == true && context.mounted) {
            await dashboardProvider.loadDashboard(tasksProvider.allTasks);
          }
        },
        child: const Icon(Icons.add_rounded),
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
            child: TextField(
              onChanged: tasksProvider.setSearchQuery,
              decoration: const InputDecoration(
                hintText: 'Search by title, subject, or description...',
                prefixIcon: Icon(Icons.search_rounded),
              ),
            ),
          ),
          SizedBox(
            height: 44,
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              children: [
                FilterChip(
                  label: const Text('All'),
                  selected: tasksProvider.selectedStatus == null,
                  onSelected: (_) => tasksProvider.setStatusFilter(null),
                ),
                const SizedBox(width: 8),
                ...AppConstants.statuses.map(
                  (status) => Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: FilterChip(
                      label: Text(status),
                      selected: tasksProvider.selectedStatus == status,
                      onSelected: (selected) => tasksProvider
                          .setStatusFilter(selected ? status : null),
                    ),
                  ),
                ),
              ],
            ),
          ),
          SizedBox(
            height: 44,
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              children: AppConstants.categories
                  .map(
                    (cat) => Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(cat),
                        selected: tasksProvider.selectedCategory == cat,
                        onSelected: (selected) => tasksProvider
                            .setCategoryFilter(selected ? cat : null),
                      ),
                    ),
                  )
                  .toList(),
            ),
          ),
          const SizedBox(height: 6),
          Expanded(
            child: tasksProvider.isLoading
                ? const Center(child: CircularProgressIndicator())
                : tasks.isEmpty
                    ? Center(
                        child: Padding(
                          padding: const EdgeInsets.all(24),
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(Icons.inbox_outlined, size: 42),
                              const SizedBox(height: 10),
                              const Text('No tasks match your filters.'),
                              const SizedBox(height: 8),
                              OutlinedButton(
                                onPressed: () async {
                                  await tasksProvider.seedDemoTasks();
                                  if (context.mounted) {
                                    await dashboardProvider
                                        .loadDashboard(tasksProvider.allTasks);
                                  }
                                },
                                child: const Text('Seed Sample Tasks'),
                              ),
                            ],
                          ),
                        ),
                      )
                    : RefreshIndicator(
                        onRefresh: tasksProvider.loadTasks,
                        child: ListView.separated(
                          padding: const EdgeInsets.fromLTRB(16, 4, 16, 88),
                          itemCount: tasks.length,
                          separatorBuilder: (_, __) =>
                              const SizedBox(height: 10),
                          itemBuilder: (context, index) {
                            final task = tasks[index];
                            return TaskCard(
                              task: task,
                              onTap: () async {
                                await Navigator.of(context).push(
                                  MaterialPageRoute(
                                    builder: (_) =>
                                        TaskDetailsScreen(taskId: task.id),
                                  ),
                                );
                                if (context.mounted) {
                                  await dashboardProvider
                                      .loadDashboard(tasksProvider.allTasks);
                                }
                              },
                              onToggleComplete: () async {
                                await tasksProvider.toggleComplete(task);
                                if (context.mounted) {
                                  await dashboardProvider
                                      .loadDashboard(tasksProvider.allTasks);
                                }
                              },
                            );
                          },
                        ),
                      ),
          ),
        ],
      ),
    );
  }
}
