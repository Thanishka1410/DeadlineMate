import 'package:intl/intl.dart';

class AppDateUtils {
  AppDateUtils._();

  static DateTime? tryParse(String? iso) {
    if (iso == null || iso.trim().isEmpty) return null;
    return DateTime.tryParse(iso)?.toLocal();
  }

  static String formatDeadline(String? iso) {
    final dt = tryParse(iso);
    if (dt == null) return 'No deadline set';
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);
    final target = DateTime(dt.year, dt.month, dt.day);
    final diffDays = target.difference(today).inDays;

    final timePart = DateFormat('h:mm a').format(dt);
    if (diffDays == 0) return 'Today, $timePart';
    if (diffDays == 1) return 'Tomorrow, $timePart';
    if (diffDays == -1) return 'Yesterday, $timePart';
    return DateFormat('MMM d, y • h:mm a').format(dt);
  }

  static String formatShortDate(String? iso) {
    final dt = tryParse(iso);
    if (dt == null) return 'TBD';
    return DateFormat('MMM d').format(dt);
  }
}
