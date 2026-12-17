class AppConstants {
  AppConstants._();

  static const String appName = 'DeadlineMate AI';
  static const String tagline = 'Smart academic deadlines, zero manual clutter.';

  static const List<String> categories = [
    'Assignment',
    'Examination',
    'Lab Record',
    'Project',
    'Seminar',
    'Presentation',
    'Fee Payment',
    'Other',
  ];

  static const List<String> priorities = ['High', 'Medium', 'Low'];

  static const List<String> statuses = [
    'Not Started',
    'In Progress',
    'Completed',
    'Overdue',
  ];

  static const List<String> sources = [
    'Manual',
    'Gmail',
    'Google Classroom',
    'WhatsApp Share',
    'PDF',
    'Image OCR',
    'AI Text',
  ];
}
