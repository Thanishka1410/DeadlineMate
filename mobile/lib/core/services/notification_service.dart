import 'package:deadlinemate_ai/features/settings/settings_provider.dart';
import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:timezone/data/latest_all.dart' as tzdata;
import 'package:timezone/timezone.dart' as tz;

/// Manages Android-compatible local notifications via flutter_local_notifications.
///
/// Android Limitations:
/// - Exact alarm delivery (`exactAllowWhileIdle`) on Android 12+ requires user/system
///   exact alarm permission; if denied, `inexactAllowWhileIdle` is used safely.
/// - Aggressive OEM battery optimization (Doze/App Standby) can delay background
///   reminders unless the student exempts DeadlineMate AI in Battery Settings.
class LocalNotificationService {
  final FlutterLocalNotificationsPlugin _plugin =
      FlutterLocalNotificationsPlugin();
  bool _initialized = false;

  static const _channelId = 'deadlinemate_reminders';
  static const _channelName = 'Academic Deadline Reminders';
  static const _channelDesc =
      'Reminders 3 days before, 1 day before, on deadline day, and for overdue tasks.';

  Future<void> initialize() async {
    if (_initialized) return;
    tzdata.initializeTimeZones();

    const androidInit = AndroidInitializationSettings('@mipmap/ic_launcher');
    const initSettings = InitializationSettings(android: androidInit);
    await _plugin.initialize(initSettings);

    final androidImpl = _plugin.resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin>();
    await androidImpl?.requestNotificationsPermission();
    await androidImpl?.createNotificationChannel(
      const AndroidNotificationChannel(
        _channelId,
        _channelName,
        description: _channelDesc,
        importance: Importance.high,
      ),
    );
    _initialized = true;
  }

  int _notificationId(String taskId, int slot) {
    return (taskId.hashCode & 0x0FFFFFFF) * 10 + slot;
  }

  Future<void> cancelForTask(String taskId) async {
    await initialize();
    for (int slot = 0; slot < 4; slot++) {
      await _plugin.cancel(_notificationId(taskId, slot));
    }
  }

  Future<void> scheduleForTask(
    TaskModel task,
    SettingsProvider settings,
  ) async {
    await initialize();
    await cancelForTask(task.id);

    if (task.isCompleted || task.deadline == null) return;
    final parsed = DateTime.tryParse(task.deadline!);
    if (parsed == null) return;

    final now = DateTime.now();
    final localDeadline = parsed.toLocal();
    const details = NotificationDetails(
      android: AndroidNotificationDetails(
        _channelId,
        _channelName,
        channelDescription: _channelDesc,
        importance: Importance.high,
        priority: Priority.high,
      ),
    );

    final schedules = <(int slot, DateTime when, String body)>[
      if (settings.notifyThreeDaysBefore)
        (
          0,
          localDeadline.subtract(const Duration(days: 3)),
          '${task.subject}: "${task.title}" is due in 3 days.',
        ),
      if (settings.notifyOneDayBefore)
        (
          1,
          localDeadline.subtract(const Duration(days: 1)),
          '${task.subject}: "${task.title}" is due tomorrow.',
        ),
      if (settings.notifyDeadlineDay)
        (
          2,
          DateTime(localDeadline.year, localDeadline.month, localDeadline.day, 9, 0),
          '${task.subject}: "${task.title}" is due today.',
        ),
      if (settings.notifyOverdue)
        (
          3,
          localDeadline.add(const Duration(hours: 1)),
          'Overdue: "${task.title}" (${task.subject}) has passed its deadline.',
        ),
    ];

    for (final item in schedules) {
      if (item.$2.isAfter(now)) {
        await _plugin.zonedSchedule(
          _notificationId(task.id, item.$1),
          'DeadlineMate Reminder',
          item.$3,
          tz.TZDateTime.from(item.$2, tz.local),
          details,
          androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
          uiLocalNotificationDateInterpretation:
              UILocalNotificationDateInterpretation.absoluteTime,
        );
      }
    }
  }

  Future<void> rescheduleAll(
    List<TaskModel> tasks,
    SettingsProvider settings,
  ) async {
    await initialize();
    await _plugin.cancelAll();
    for (final task in tasks) {
      await scheduleForTask(task, settings);
    }
  }
}
