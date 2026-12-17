class ApiConstants {
  ApiConstants._();

  // Default Android emulator localhost alias; configurable in Profile/Settings.
  static const String defaultBaseUrl = 'http://10.0.2.2:8000';
  static const String healthEndpoint = '/health';
  static const String dashboardEndpoint = '/api/v1/dashboard';
  static const String tasksEndpoint = '/api/v1/tasks';
  static const String seedDemoEndpoint = '/api/v1/tasks/seed-demo';
  static const String userProfileEndpoint = '/api/v1/users/me';
  static const String integrationsEndpoint = '/api/v1/integrations';
  static const String aiExtractEndpoint = '/api/v1/ai/extract';
  static const String aiReviewsEndpoint = '/api/v1/ai/reviews';
  static const String documentExtractEndpoint = '/api/v1/documents/extract';
  static const String shareTextEndpoint = '/api/v1/documents/share-text';
  static const String ocrTextEndpoint = '/api/v1/documents/ocr-text';
  static const String gmailSyncEndpoint = '/api/v1/gmail/sync';
  static const String classroomSyncEndpoint = '/api/v1/classroom/sync';
  static const String assistantChatEndpoint = '/api/v1/assistant/chat';
  static const String taskMergeEndpoint = '/api/v1/tasks/merge';
}
