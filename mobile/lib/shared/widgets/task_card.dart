import 'package:deadlinemate_ai/core/utils/date_utils.dart';
import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:deadlinemate_ai/shared/widgets/priority_badge.dart';
import 'package:deadlinemate_ai/shared/widgets/status_chip.dart';
import 'package:flutter/material.dart';

class TaskCard extends StatelessWidget {
  final TaskModel task;
  final VoidCallback onTap;
  final VoidCallback? onToggleComplete;

  const TaskCard({
    super.key,
    required this.task,
    required this.onTap,
    this.onToggleComplete,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;

    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(16),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (onToggleComplete != null)
                    Padding(
                      padding: const EdgeInsets.only(right: 10, top: 2),
                      child: InkWell(
                        onTap: onToggleComplete,
                        borderRadius: BorderRadius.circular(20),
                        child: Icon(
                          task.isCompleted
                              ? Icons.check_circle_rounded
                              : Icons.radio_button_unchecked_rounded,
                          color: task.isCompleted
                              ? const Color(0xFF15803D)
                              : scheme.outline,
                          size: 22,
                        ),
                      ),
                    ),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          task.title,
                          style: textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w600,
                            decoration: task.isCompleted
                                ? TextDecoration.lineThrough
                                : null,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '${task.subject} • ${task.category}',
                          style: textTheme.bodySmall?.copyWith(
                            color: scheme.onSurfaceVariant,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ],
                    ),
                  ),
                  PriorityBadge(priority: task.priority),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      Icon(
                        Icons.schedule_rounded,
                        size: 15,
                        color: task.isOverdue
                            ? scheme.error
                            : scheme.onSurfaceVariant,
                      ),
                      const SizedBox(width: 5),
                      Text(
                        AppDateUtils.formatDeadline(task.deadline),
                        style: textTheme.bodySmall?.copyWith(
                          color: task.isOverdue
                              ? scheme.error
                              : scheme.onSurfaceVariant,
                          fontWeight: task.isOverdue
                              ? FontWeight.w600
                              : FontWeight.w400,
                        ),
                      ),
                    ],
                  ),
                  StatusChip(status: task.status),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
