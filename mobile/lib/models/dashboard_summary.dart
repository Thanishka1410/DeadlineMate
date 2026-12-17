import 'package:deadlinemate_ai/models/task_model.dart';

class DailyProductivityPoint {
  final String date;
  final String label;
  final int dueCount;
  final int completedCount;

  const DailyProductivityPoint({
    required this.date,
    required this.label,
    required this.dueCount,
    required this.completedCount,
  });

  factory DailyProductivityPoint.fromJson(Map<String, dynamic> json) {
    return DailyProductivityPoint(
      date: json['date'] as String,
      label: json['label'] as String,
      dueCount: (json['due_count'] as num).toInt(),
      completedCount: (json['completed_count'] as num).toInt(),
    );
  }
}

class DashboardSummary {
  final String greeting;
  final String currentDate;
  final String timezone;
  final int pendingCount;
  final int dueTodayCount;
  final int dueTomorrowCount;
  final int upcomingCount;
  final int overdueCount;
  final int completedCount;
  final List<DailyProductivityPoint> weeklyProductivity;
  final List<TaskModel> urgentTasks;
  final List<TaskModel> recentDetectedTasks;

  const DashboardSummary({
    required this.greeting,
    required this.currentDate,
    required this.timezone,
    required this.pendingCount,
    required this.dueTodayCount,
    required this.dueTomorrowCount,
    required this.upcomingCount,
    required this.overdueCount,
    required this.completedCount,
    required this.weeklyProductivity,
    required this.urgentTasks,
    required this.recentDetectedTasks,
  });

  factory DashboardSummary.fromJson(Map<String, dynamic> json) {
    return DashboardSummary(
      greeting: json['greeting'] as String,
      currentDate: json['current_date'] as String,
      timezone: json['timezone'] as String,
      pendingCount: (json['pending_count'] as num).toInt(),
      dueTodayCount: (json['due_today_count'] as num).toInt(),
      dueTomorrowCount: (json['due_tomorrow_count'] as num).toInt(),
      upcomingCount: (json['upcoming_count'] as num).toInt(),
      overdueCount: (json['overdue_count'] as num).toInt(),
      completedCount: (json['completed_count'] as num).toInt(),
      weeklyProductivity: (json['weekly_productivity'] as List<dynamic>)
          .map((e) => DailyProductivityPoint.fromJson(e as Map<String, dynamic>))
          .toList(),
      urgentTasks: (json['urgent_tasks'] as List<dynamic>)
          .map((e) => TaskModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      recentDetectedTasks: (json['recent_detected_tasks'] as List<dynamic>)
          .map((e) => TaskModel.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}
