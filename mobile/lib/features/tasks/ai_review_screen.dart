import 'package:deadlinemate_ai/core/constants/app_constants.dart';
import 'package:deadlinemate_ai/core/utils/date_utils.dart';
import 'package:deadlinemate_ai/features/dashboard/dashboard_provider.dart';
import 'package:deadlinemate_ai/features/settings/settings_provider.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:deadlinemate_ai/models/extraction_models.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class AiReviewScreen extends StatefulWidget {
  const AiReviewScreen({super.key});

  @override
  State<AiReviewScreen> createState() => _AiReviewScreenState();
}

class _AiReviewScreenState extends State<AiReviewScreen> {
  final _announcementController = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<TasksProvider>().loadPendingReviews();
    });
  }

  @override
  void dispose() {
    _announcementController.dispose();
    super.dispose();
  }

  Future<void> _runExtraction() async {
    final text = _announcementController.text.trim();
    if (text.length < 3) return;
    final tasks = context.read<TasksProvider>();
    final dashboard = context.read<DashboardProvider>();
    final tz = context.read<SettingsProvider>().profile?.timezone ?? 'Asia/Kolkata';

    final result = await tasks.extractFromAnnouncement(text, timezone: tz);
    if (!mounted) return;
    if (result != null) {
      await dashboard.loadDashboard(tasks.allTasks);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'Extracted ${result.tasks.length} task(s): '
            '${result.autoSavedCount} auto-saved, '
            '${result.reviewRequiredCount + result.needsInputCount} queued for review.',
          ),
        ),
      );
    } else if (tasks.errorMessage != null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(tasks.errorMessage!)),
      );
    }
  }

  Future<void> _openConfirmDialog(ExtractionReviewModel review) async {
    final titleCtrl = TextEditingController(text: review.title);
    final subjectCtrl = TextEditingController(text: review.subject);
    String category = AppConstants.categories.contains(review.category)
        ? review.category
        : 'Other';
    String priority = AppConstants.priorities.contains(review.priority)
        ? review.priority
        : 'Medium';
    DateTime? deadline = AppDateUtils.tryParse(review.deadline);

    final approved = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setModalState) => AlertDialog(
          title: const Text('Confirm & Edit Task'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (review.ambiguityNotes != null) ...[
                  Text(
                    review.ambiguityNotes!,
                    style: TextStyle(
                      fontSize: 12,
                      color: Theme.of(ctx).colorScheme.error,
                    ),
                  ),
                  const SizedBox(height: 10),
                ],
                TextField(
                  controller: titleCtrl,
                  decoration: const InputDecoration(labelText: 'Title'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: subjectCtrl,
                  decoration: const InputDecoration(labelText: 'Subject'),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: category,
                  decoration: const InputDecoration(labelText: 'Category'),
                  items: AppConstants.categories
                      .map((c) => DropdownMenuItem(value: c, child: Text(c)))
                      .toList(),
                  onChanged: (v) => setModalState(() => category = v!),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: priority,
                  decoration: const InputDecoration(labelText: 'Priority'),
                  items: AppConstants.priorities
                      .map((p) => DropdownMenuItem(value: p, child: Text(p)))
                      .toList(),
                  onChanged: (v) => setModalState(() => priority = v!),
                ),
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  onPressed: () async {
                    final now = DateTime.now();
                    final d = await showDatePicker(
                      context: ctx,
                      initialDate: deadline ?? now.add(const Duration(days: 1)),
                      firstDate: now.subtract(const Duration(days: 30)),
                      lastDate: now.add(const Duration(days: 365)),
                    );
                    if (d != null) {
                      setModalState(() {
                        deadline = DateTime(d.year, d.month, d.day, 23, 59);
                      });
                    }
                  },
                  icon: const Icon(Icons.event_rounded),
                  label: Text(
                    deadline == null
                        ? 'Set Missing Deadline'
                        : AppDateUtils.formatDeadline(
                            deadline!.toUtc().toIso8601String(),
                          ),
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Approve & Save'),
            ),
          ],
        ),
      ),
    );

    if (approved == true && mounted) {
      final tasks = context.read<TasksProvider>();
      final dashboard = context.read<DashboardProvider>();
      await tasks.confirmReview(review.id, {
        'title': titleCtrl.text.trim(),
        'subject': subjectCtrl.text.trim(),
        'category': category,
        'priority': priority,
        if (deadline != null) 'deadline': deadline!.toUtc().toIso8601String(),
      });
      await dashboard.loadDashboard(tasks.allTasks);
    }
    titleCtrl.dispose();
    subjectCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final tasks = context.watch<TasksProvider>();
    final reviews = tasks.pendingReviews;
    final lastResult = tasks.lastExtraction;
    final scheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppBar(title: const Text('AI Extraction & Review')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Paste Academic Announcement',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                  ),
                  const SizedBox(height: 8),
                  TextField(
                    controller: _announcementController,
                    maxLines: 4,
                    decoration: const InputDecoration(
                      hintText:
                          'e.g. Students must submit the DBMS assignment by December 20. The CN lab record should be completed before Monday.',
                    ),
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    children: [
                      ActionChip(
                        label: const Text('Load Example'),
                        onPressed: () {
                          _announcementController.text =
                              'Students must submit the DBMS assignment by December 20. The CN lab record should be completed before Monday.';
                        },
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton.icon(
                      onPressed: tasks.isExtracting ? null : _runExtraction,
                      icon: tasks.isExtracting
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.auto_awesome_rounded),
                      label: Text(
                        tasks.isExtracting
                            ? 'Analyzing...'
                            : 'Extract Deadlines with AI',
                      ),
                    ),
                  ),
                  if (lastResult != null) ...[
                    const SizedBox(height: 12),
                    Text(
                      'Engine: ${lastResult.modelUsed}'
                      '${lastResult.usedMock ? ' (Mock Fallback)' : ''}',
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                            color: scheme.onSurfaceVariant,
                          ),
                    ),
                  ],
                ],
              ),
            ),
          ),
          const SizedBox(height: 18),
          Text(
            'Pending Verification (${reviews.length})',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
          ),
          const SizedBox(height: 8),
          if (reviews.isEmpty)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(20),
                child: Text(
                  'No medium or low-confidence tasks waiting for confirmation.',
                ),
              ),
            )
          else
            ...reviews.map(
              (review) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(
                              child: Text(
                                review.title,
                                style: const TextStyle(
                                  fontWeight: FontWeight.w700,
                                  fontSize: 15,
                                ),
                              ),
                            ),
                            Chip(
                              label: Text(
                                '${review.confidenceTier.toUpperCase()} '
                                '(${(review.confidence * 100).round()}%)',
                              ),
                              backgroundColor: review.confidenceTier == 'low'
                                  ? scheme.errorContainer
                                  : scheme.tertiaryContainer,
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '${review.subject} • ${review.category} • ${AppDateUtils.formatDeadline(review.deadline)}',
                        ),
                        if (review.ambiguityNotes != null) ...[
                          const SizedBox(height: 6),
                          Text(
                            review.ambiguityNotes!,
                            style: TextStyle(
                              fontSize: 12,
                              color: scheme.error,
                            ),
                          ),
                        ],
                        const SizedBox(height: 12),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.end,
                          children: [
                            TextButton(
                              onPressed: () => tasks.dismissReview(review.id),
                              child: const Text('Dismiss'),
                            ),
                            const SizedBox(width: 8),
                            FilledButton.tonal(
                              onPressed: () => _openConfirmDialog(review),
                              child: const Text('Edit & Approve'),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
