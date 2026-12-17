import 'package:deadlinemate_ai/core/services/api_client.dart';
import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:flutter/foundation.dart';

class AssistantMessage {
  final String text;
  final bool isUser;
  final DateTime timestamp;
  final String? sourceLabel;

  const AssistantMessage({
    required this.text,
    required this.isUser,
    required this.timestamp,
    this.sourceLabel,
  });
}

class AssistantProvider extends ChangeNotifier {
  final ApiClient? apiClient;

  AssistantProvider({this.apiClient});

  bool _isThinking = false;
  bool get isThinking => _isThinking;

  final List<AssistantMessage> _messages = [
    AssistantMessage(
      text:
          'Hi! Ask me about deadlines due today, this week, specific subjects like DBMS, same-day deadline clashes, or overdue tasks.',
      isUser: false,
      timestamp: DateTime.now(),
    ),
  ];

  List<AssistantMessage> get messages => List.unmodifiable(_messages);

  Future<void> askQuestion(String question, List<TaskModel> currentTasks) async {
    final trimmed = question.trim();
    if (trimmed.isEmpty) return;

    _messages.add(
      AssistantMessage(text: trimmed, isUser: true, timestamp: DateTime.now()),
    );
    _isThinking = true;
    notifyListeners();

    try {
      if (apiClient != null) {
        final data = await apiClient!.askAssistant(trimmed);
        final answer = data['answer'] as String;
        final model = data['model_used'] as String?;
        _messages.add(
          AssistantMessage(
            text: answer,
            isUser: false,
            timestamp: DateTime.now(),
            sourceLabel: model,
          ),
        );
        return;
      }
    } catch (_) {
      // Fall back to deterministic local list query when backend is offline
    } finally {
      _isThinking = false;
    }

    final q = trimmed.toLowerCase();
    final pending = currentTasks.where((t) => !t.isCompleted).toList();
    final overdue = pending.where((t) => t.isOverdue).toList();

    String reply;
    if (q.contains('overdue')) {
      reply = overdue.isEmpty
          ? 'You have no overdue tasks right now.'
          : 'You have ${overdue.length} overdue task(s): ${overdue.map((e) => e.title).join(', ')}.';
    } else if (q.contains('today')) {
      final now = DateTime.now();
      final dueToday = pending.where((t) {
        final dt = t.deadline != null
            ? DateTime.tryParse(t.deadline!)?.toLocal()
            : null;
        return dt != null &&
            dt.year == now.year &&
            dt.month == now.month &&
            dt.day == now.day;
      }).toList();
      reply = dueToday.isEmpty
          ? 'Nothing is strictly due today. You have ${pending.length} total pending task(s).'
          : 'Due today (${dueToday.length}): ${dueToday.map((e) => '${e.title} (${e.subject})').join(', ')}.';
    } else {
      reply = pending.isEmpty
          ? 'All caught up! You have 0 pending tasks.'
          : 'You currently have ${pending.length} pending task(s). Top priority: ${pending.first.title} (${pending.first.subject}).';
    }

    _messages.add(
      AssistantMessage(
        text: reply,
        isUser: false,
        timestamp: DateTime.now(),
        sourceLabel: 'offline-local-cache',
      ),
    );
    notifyListeners();
  }
}
