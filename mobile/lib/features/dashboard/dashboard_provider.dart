import 'package:deadlinemate_ai/core/services/api_client.dart';
import 'package:deadlinemate_ai/models/dashboard_summary.dart';
import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:flutter/foundation.dart';
import 'package:intl/intl.dart';

class DashboardProvider extends ChangeNotifier {
  final ApiClient apiClient;

  DashboardProvider({required this.apiClient});

  DashboardSummary? _summary;
  bool _isLoading = false;
  bool _isUsingLocalFallback = false;

  DashboardSummary? get summary => _summary;
  bool get isLoading => _isLoading;
  bool get isUsingLocalFallback => _isUsingLocalFallback;

  Future<void> loadDashboard(List<TaskModel> fallbackTasks) async {
    _isLoading = true;
    notifyListeners();

    try {
      _summary = await apiClient.fetchDashboard();
      _isUsingLocalFallback = false;
    } catch (_) {
      _summary = _buildLocalSummary(fallbackTasks);
      _isUsingLocalFallback = true;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  DashboardSummary _buildLocalSummary(List<TaskModel> tasks) {
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);
    final tomorrow = today.add(const Duration(days: 1));
    final greeting = now.hour < 12
        ? 'Good morning'
        : (now.hour < 17 ? 'Good afternoon' : 'Good evening');

    int pending = 0;
    int dueToday = 0;
    int dueTomorrow = 0;
    int upcoming = 0;
    int overdue = 0;
    int completed = 0;
    final urgent = <TaskModel>[];

    for (final task in tasks) {
      if (task.isCompleted) {
        completed++;
        continue;
      }
      pending++;
      if (task.isOverdue) {
        overdue++;
        urgent.add(task);
        continue;
      }
      final dt = task.deadline != null
          ? DateTime.tryParse(task.deadline!)?.toLocal()
          : null;
      if (dt != null) {
        final d = DateTime(dt.year, dt.month, dt.day);
        if (d == today) {
          dueToday++;
          urgent.add(task);
        } else if (d == tomorrow) {
          dueTomorrow++;
          urgent.add(task);
        } else if (d.isAfter(tomorrow)) {
          upcoming++;
          if (d.difference(today).inDays <= 7) {
            urgent.add(task);
          }
        }
      }
    }

    final week = List.generate(7, (index) {
      final d = today.subtract(Duration(days: 6 - index));
      final dateStr = DateFormat('yyyy-MM-dd').format(d);
      final label = DateFormat('E').format(d);
      final dueCount = tasks.where((t) {
        final dt = t.deadline != null
            ? DateTime.tryParse(t.deadline!)?.toLocal()
            : null;
        return dt != null && DateFormat('yyyy-MM-dd').format(dt) == dateStr;
      }).length;
      final completedCount = tasks.where((t) {
        if (!t.isCompleted) return false;
        final dt = DateTime.tryParse(t.updatedAt)?.toLocal();
        return dt != null && DateFormat('yyyy-MM-dd').format(dt) == dateStr;
      }).length;
      return DailyProductivityPoint(
        date: dateStr,
        label: label,
        dueCount: dueCount,
        completedCount: completedCount,
      );
    });

    return DashboardSummary(
      greeting: greeting,
      currentDate: DateFormat('EEEE, MMM d, y').format(now),
      timezone: now.timeZoneName,
      pendingCount: pending,
      dueTodayCount: dueToday,
      dueTomorrowCount: dueTomorrow,
      upcomingCount: upcoming,
      overdueCount: overdue,
      completedCount: completed,
      weeklyProductivity: week,
      urgentTasks: urgent.take(6).toList(),
      recentDetectedTasks: tasks.take(5).toList(),
    );
  }
}
