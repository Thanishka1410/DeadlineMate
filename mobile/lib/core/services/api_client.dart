import 'dart:convert';
import 'dart:io';

import 'package:deadlinemate_ai/core/constants/api_constants.dart';
import 'package:deadlinemate_ai/models/dashboard_summary.dart';
import 'package:deadlinemate_ai/models/extraction_models.dart';
import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:deadlinemate_ai/models/user_profile.dart';
import 'package:http/http.dart' as http;

class ApiException implements Exception {
  final int? statusCode;
  final String message;

  const ApiException(this.message, {this.statusCode});

  @override
  String toString() => 'ApiException($statusCode): $message';
}

class ApiClient {
  String baseUrl;
  final http.Client _http;

  ApiClient({
    this.baseUrl = ApiConstants.defaultBaseUrl,
    http.Client? httpClient,
  }) : _http = httpClient ?? http.Client();

  Uri _uri(String path, [Map<String, String>? queryParameters]) {
    final cleanBase = baseUrl.endsWith('/')
        ? baseUrl.substring(0, baseUrl.length - 1)
        : baseUrl;
    return Uri.parse('$cleanBase$path').replace(
      queryParameters: queryParameters?.isNotEmpty == true ? queryParameters : null,
    );
  }

  Future<bool> checkHealth() async {
    try {
      final resp = await _http
          .get(_uri(ApiConstants.healthEndpoint))
          .timeout(const Duration(seconds: 4));
      return resp.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  Future<DashboardSummary> fetchDashboard() async {
    final resp = await _http
        .get(_uri(ApiConstants.dashboardEndpoint))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to load dashboard', statusCode: resp.statusCode);
    }
    return DashboardSummary.fromJson(
      jsonDecode(resp.body) as Map<String, dynamic>,
    );
  }

  Future<List<TaskModel>> fetchTasks({
    String? status,
    String? category,
    String? priority,
    String? search,
  }) async {
    final params = <String, String>{};
    if (status != null && status.isNotEmpty) params['status'] = status;
    if (category != null && category.isNotEmpty) params['category'] = category;
    if (priority != null && priority.isNotEmpty) params['priority'] = priority;
    if (search != null && search.isNotEmpty) params['search'] = search;

    final resp = await _http
        .get(_uri(ApiConstants.tasksEndpoint, params))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to load tasks', statusCode: resp.statusCode);
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    final list = decoded['tasks'] as List<dynamic>;
    return list
        .map((e) => TaskModel.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<TaskModel> createTask(Map<String, dynamic> payload) async {
    final resp = await _http
        .post(
          _uri(ApiConstants.tasksEndpoint),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(payload),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 201) {
      throw ApiException('Failed to create task', statusCode: resp.statusCode);
    }
    return TaskModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<TaskModel> updateTask(String id, Map<String, dynamic> payload) async {
    final resp = await _http
        .patch(
          _uri('${ApiConstants.tasksEndpoint}/$id'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(payload),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to update task', statusCode: resp.statusCode);
    }
    return TaskModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<TaskModel> completeTask(String id) async {
    final resp = await _http
        .post(_uri('${ApiConstants.tasksEndpoint}/$id/complete'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to complete task', statusCode: resp.statusCode);
    }
    return TaskModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<void> deleteTask(String id) async {
    final resp = await _http
        .delete(_uri('${ApiConstants.tasksEndpoint}/$id'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 204) {
      throw ApiException('Failed to delete task', statusCode: resp.statusCode);
    }
  }

  Future<int> seedDemoTasks() async {
    final resp = await _http
        .post(_uri(ApiConstants.seedDemoEndpoint))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 201) {
      throw ApiException('Failed to seed demo tasks', statusCode: resp.statusCode);
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    return (decoded['seeded_count'] as num).toInt();
  }

  Future<UserProfile> fetchUserProfile() async {
    final resp = await _http
        .get(_uri(ApiConstants.userProfileEndpoint))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to load profile', statusCode: resp.statusCode);
    }
    return UserProfile.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<UserProfile> updateUserProfile({
    String? name,
    String? email,
    String? timezone,
  }) async {
    final body = <String, dynamic>{};
    if (name != null) body['name'] = name;
    if (email != null) body['email'] = email;
    if (timezone != null) body['timezone'] = timezone;

    final resp = await _http
        .put(
          _uri(ApiConstants.userProfileEndpoint),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(body),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to update profile', statusCode: resp.statusCode);
    }
    return UserProfile.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<ExtractionResultModel> extractFromText({
    required String text,
    String source = 'AI Text',
    String timezone = 'Asia/Kolkata',
  }) async {
    final resp = await _http
        .post(
          _uri(ApiConstants.aiExtractEndpoint),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'text': text,
            'source': source,
            'timezone': timezone,
            'announcement_timestamp': DateTime.now().toUtc().toIso8601String(),
            'auto_save': true,
          }),
        )
        .timeout(const Duration(seconds: 25));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to extract tasks', statusCode: resp.statusCode);
    }
    return ExtractionResultModel.fromJson(
      jsonDecode(resp.body) as Map<String, dynamic>,
    );
  }

  Future<List<ExtractionReviewModel>> fetchPendingReviews() async {
    final resp = await _http
        .get(_uri(ApiConstants.aiReviewsEndpoint))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to load pending reviews', statusCode: resp.statusCode);
    }
    final list = jsonDecode(resp.body) as List<dynamic>;
    return list
        .map((e) => ExtractionReviewModel.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<TaskModel> confirmReview(
    String reviewId,
    Map<String, dynamic> edits,
  ) async {
    final resp = await _http
        .post(
          _uri('${ApiConstants.aiReviewsEndpoint}/$reviewId/confirm'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(edits),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw ApiException('Failed to confirm review', statusCode: resp.statusCode);
    }
    return TaskModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<void> dismissReview(String reviewId) async {
    final resp = await _http
        .delete(_uri('${ApiConstants.aiReviewsEndpoint}/$reviewId'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 204) {
      throw ApiException('Failed to dismiss review', statusCode: resp.statusCode);
    }
  }

  Future<Map<String, dynamic>> uploadDocument(
    File file, {
    String timezone = 'Asia/Kolkata',
  }) async {
    final request = http.MultipartRequest(
      'POST',
      _uri(ApiConstants.documentExtractEndpoint),
    )
      ..fields['timezone'] = timezone
      ..fields['auto_save'] = 'true'
      ..files.add(await http.MultipartFile.fromPath('file', file.path));

    final streamed = await request.send().timeout(const Duration(seconds: 30));
    final body = await streamed.stream.bytesToString();
    if (streamed.statusCode != 200) {
      throw ApiException(
        'Document upload failed',
        statusCode: streamed.statusCode,
      );
    }
    return jsonDecode(body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> syncGmail({bool? useMock}) async {
    final params = useMock != null ? {'use_mock': '$useMock'} : <String, String>{};
    final resp = await _http
        .post(_uri(ApiConstants.gmailSyncEndpoint, params))
        .timeout(const Duration(seconds: 20));
    if (resp.statusCode != 200) {
      throw ApiException('Gmail sync failed', statusCode: resp.statusCode);
    }
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> syncClassroom({bool? useMock}) async {
    final params = useMock != null ? {'use_mock': '$useMock'} : <String, String>{};
    final resp = await _http
        .post(_uri(ApiConstants.classroomSyncEndpoint, params))
        .timeout(const Duration(seconds: 20));
    if (resp.statusCode != 200) {
      throw ApiException('Classroom sync failed', statusCode: resp.statusCode);
    }
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> askAssistant(String question) async {
    final resp = await _http
        .post(
          _uri(ApiConstants.assistantChatEndpoint),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'question': question}),
        )
        .timeout(const Duration(seconds: 20));
    if (resp.statusCode != 200) {
      throw ApiException('Assistant request failed', statusCode: resp.statusCode);
    }
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }
}
