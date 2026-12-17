import 'package:deadlinemate_ai/core/constants/app_constants.dart';
import 'package:deadlinemate_ai/core/utils/date_utils.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class TaskFormSheet extends StatefulWidget {
  final TaskModel? existingTask;

  const TaskFormSheet({super.key, this.existingTask});

  @override
  State<TaskFormSheet> createState() => _TaskFormSheetState();
}

class _TaskFormSheetState extends State<TaskFormSheet> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _titleController;
  late final TextEditingController _subjectController;
  late final TextEditingController _descriptionController;

  late String _category;
  late String _priority;
  late String _status;
  DateTime? _deadline;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    final t = widget.existingTask;
    _titleController = TextEditingController(text: t?.title ?? '');
    _subjectController = TextEditingController(text: t?.subject ?? '');
    _descriptionController = TextEditingController(text: t?.description ?? '');
    _category = t?.category ?? AppConstants.categories.first;
    _priority = t?.priority ?? 'Medium';
    _status = t?.status ?? 'Not Started';
    _deadline = AppDateUtils.tryParse(t?.deadline);
  }

  @override
  void dispose() {
    _titleController.dispose();
    _subjectController.dispose();
    _descriptionController.dispose();
    super.dispose();
  }

  Future<void> _pickDeadline() async {
    final now = DateTime.now();
    final date = await showDatePicker(
      context: context,
      initialDate: _deadline ?? now.add(const Duration(days: 1)),
      firstDate: now.subtract(const Duration(days: 365)),
      lastDate: now.add(const Duration(days: 730)),
    );
    if (date == null || !mounted) return;
    final time = await showTimePicker(
      context: context,
      initialTime: _deadline != null
          ? TimeOfDay.fromDateTime(_deadline!)
          : const TimeOfDay(hour: 23, minute: 59),
    );
    if (!mounted) return;
    final resolvedTime = time ?? const TimeOfDay(hour: 23, minute: 59);
    setState(() {
      _deadline = DateTime(
        date.year,
        date.month,
        date.day,
        resolvedTime.hour,
        resolvedTime.minute,
      );
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _saving = true);

    final provider = context.read<TasksProvider>();
    final payload = <String, dynamic>{
      'title': _titleController.text.trim(),
      'subject': _subjectController.text.trim().isEmpty
          ? 'General'
          : _subjectController.text.trim(),
      'description': _descriptionController.text.trim(),
      'category': _category,
      'priority': _priority,
      'status': _status,
      'deadline': _deadline?.toUtc().toIso8601String(),
      if (widget.existingTask != null && _deadline == null)
        'clear_deadline': true,
    };

    if (widget.existingTask == null) {
      await provider.createTask(payload);
    } else {
      await provider.updateTask(widget.existingTask!.id, payload);
    }

    if (mounted) {
      Navigator.of(context).pop(true);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(
        20,
        20,
        20,
        MediaQuery.of(context).viewInsets.bottom + 24,
      ),
      child: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                widget.existingTask == null ? 'New Academic Task' : 'Edit Task',
                style: Theme.of(context).textTheme.titleLarge?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _titleController,
                decoration: const InputDecoration(labelText: 'Task Title'),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Enter a title' : null,
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _subjectController,
                decoration: const InputDecoration(labelText: 'Subject (e.g. DBMS)'),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _category,
                      decoration: const InputDecoration(labelText: 'Category'),
                      items: AppConstants.categories
                          .map((c) => DropdownMenuItem(value: c, child: Text(c)))
                          .toList(),
                      onChanged: (v) => setState(() => _category = v!),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _priority,
                      decoration: const InputDecoration(labelText: 'Priority'),
                      items: AppConstants.priorities
                          .map((p) => DropdownMenuItem(value: p, child: Text(p)))
                          .toList(),
                      onChanged: (v) => setState(() => _priority = v!),
                    ),
                  ),
                ],
              ),
              if (widget.existingTask != null) ...[
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: _status,
                  decoration: const InputDecoration(labelText: 'Status'),
                  items: AppConstants.statuses
                      .map((s) => DropdownMenuItem(value: s, child: Text(s)))
                      .toList(),
                  onChanged: (v) => setState(() => _status = v!),
                ),
              ],
              const SizedBox(height: 12),
              ListTile(
                contentPadding: const EdgeInsets.symmetric(horizontal: 12),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14),
                  side: BorderSide(
                    color: Theme.of(context).colorScheme.outlineVariant,
                  ),
                ),
                leading: const Icon(Icons.event_rounded),
                title: Text(
                  _deadline == null
                      ? 'Pick Deadline'
                      : AppDateUtils.formatDeadline(
                          _deadline!.toUtc().toIso8601String(),
                        ),
                ),
                trailing: _deadline != null
                    ? IconButton(
                        icon: const Icon(Icons.clear_rounded),
                        onPressed: () => setState(() => _deadline = null),
                      )
                    : null,
                onTap: _pickDeadline,
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _descriptionController,
                maxLines: 3,
                decoration: const InputDecoration(labelText: 'Description'),
              ),
              const SizedBox(height: 18),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: _saving ? null : _submit,
                  child: Text(
                    _saving
                        ? 'Saving...'
                        : (widget.existingTask == null
                            ? 'Create Task'
                            : 'Save Changes'),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
