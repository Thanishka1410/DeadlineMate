import 'package:deadlinemate_ai/core/constants/api_constants.dart';
import 'package:deadlinemate_ai/core/services/api_client.dart';
import 'package:deadlinemate_ai/models/user_profile.dart';
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

class SettingsProvider extends ChangeNotifier {
  final ApiClient apiClient;

  SettingsProvider({required this.apiClient});

  ThemeMode _themeMode = ThemeMode.system;
  bool _hasCompletedOnboarding = false;
  String _apiBaseUrl = ApiConstants.defaultBaseUrl;
  UserProfile? _profile;

  // Notification preferences (wired to local notifications in Phase 6)
  bool _notifyThreeDaysBefore = true;
  bool _notifyOneDayBefore = true;
  bool _notifyDeadlineDay = true;
  bool _notifyOverdue = true;

  ThemeMode get themeMode => _themeMode;
  bool get hasCompletedOnboarding => _hasCompletedOnboarding;
  String get apiBaseUrl => _apiBaseUrl;
  UserProfile? get profile => _profile;
  bool get notifyThreeDaysBefore => _notifyThreeDaysBefore;
  bool get notifyOneDayBefore => _notifyOneDayBefore;
  bool get notifyDeadlineDay => _notifyDeadlineDay;
  bool get notifyOverdue => _notifyOverdue;

  Future<void> initialize() async {
    final prefs = await SharedPreferences.getInstance();
    _hasCompletedOnboarding = prefs.getBool('onboarding_done') ?? false;
    _apiBaseUrl = prefs.getString('api_base_url') ?? ApiConstants.defaultBaseUrl;
    apiClient.baseUrl = _apiBaseUrl;

    final themeIdx = prefs.getInt('theme_mode') ?? 0;
    _themeMode = ThemeMode.values[themeIdx.clamp(0, 2)];

    _notifyThreeDaysBefore = prefs.getBool('notify_3d') ?? true;
    _notifyOneDayBefore = prefs.getBool('notify_1d') ?? true;
    _notifyDeadlineDay = prefs.getBool('notify_0d') ?? true;
    _notifyOverdue = prefs.getBool('notify_overdue') ?? true;
    notifyListeners();
  }

  Future<void> completeOnboarding() async {
    _hasCompletedOnboarding = true;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool('onboarding_done', true);
    notifyListeners();
  }

  Future<void> setThemeMode(ThemeMode mode) async {
    _themeMode = mode;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setInt('theme_mode', mode.index);
    notifyListeners();
  }

  Future<void> setApiBaseUrl(String url) async {
    _apiBaseUrl = url.trim();
    apiClient.baseUrl = _apiBaseUrl;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('api_base_url', _apiBaseUrl);
    notifyListeners();
  }

  Future<void> updateNotificationPrefs({
    bool? threeDays,
    bool? oneDay,
    bool? deadlineDay,
    bool? overdue,
  }) async {
    final prefs = await SharedPreferences.getInstance();
    if (threeDays != null) {
      _notifyThreeDaysBefore = threeDays;
      await prefs.setBool('notify_3d', threeDays);
    }
    if (oneDay != null) {
      _notifyOneDayBefore = oneDay;
      await prefs.setBool('notify_1d', oneDay);
    }
    if (deadlineDay != null) {
      _notifyDeadlineDay = deadlineDay;
      await prefs.setBool('notify_0d', deadlineDay);
    }
    if (overdue != null) {
      _notifyOverdue = overdue;
      await prefs.setBool('notify_overdue', overdue);
    }
    notifyListeners();
  }

  Future<void> loadProfile() async {
    try {
      _profile = await apiClient.fetchUserProfile();
      notifyListeners();
    } catch (_) {
      // Keep local/default state if offline
    }
  }

  Future<bool> saveProfile({
    required String name,
    required String email,
    required String timezone,
  }) async {
    try {
      _profile = await apiClient.updateUserProfile(
        name: name,
        email: email,
        timezone: timezone,
      );
      notifyListeners();
      return true;
    } catch (_) {
      return false;
    }
  }
}
