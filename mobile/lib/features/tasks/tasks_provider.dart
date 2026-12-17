import 'package:deadlinemate_ai/core/services/api_client.dart';
import 'package:deadlinemate_ai/core/services/local_storage_service.dart';
import 'package:deadlinemate_ai/models/extraction_models.dart';
import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:flutter/foundation.dart';

class TasksProvider extends ChangeNotifier {
  final ApiClient apiClient;
  final LocalStorageService localStorage;

  TasksProvider({
    required this.apiClient,
    required this.localStorage,
  });

  List<TaskModel> _tasks = [];
  List<ExtractionReviewModel> _pendingReviews = [];
  ExtractionResultModel? _lastExtraction;
  bool _isLoading = false;
  bool _isExtracting = false;
  bool _isOfflineMode = false;
  String? _errorMessage;

  String _searchQuery = '';
  String? _selectedStatus;
  String? _selectedCategory;

  List<TaskModel> get tasks => _filteredTasks();
  List<TaskModel> get allTasks => _tasks;
  List<ExtractionReviewModel> get pendingReviews => _pendingReviews;
  ExtractionResultModel? get lastExtraction => _lastExtraction;
  bool get isLoading => _isLoading;
  bool get isExtracting => _isExtracting;
  bool get isOfflineMode => _isOfflineMode;
  String? get errorMessage => _errorMessage;
  String get searchQuery => _searchQuery;
  String? get selectedStatus => _selectedStatus;
  String? get selectedCategory => _selectedCategory;

  void setSearchQuery(String query) {
    _searchQuery = query;
    notifyListeners();
  }

  void setStatusFilter(String? status) {
    _selectedStatus = status;
    notifyListeners();
  }

  void setCategoryFilter(String? category) {
    _selectedCategory = category;
    notifyListeners();
  }

  void clearFilters() {
    _searchQuery = '';
    _selectedStatus = null;
    _selectedCategory = null;
    notifyListeners();
  }

  List<TaskModel> _filteredTasks() {
    return _tasks.where((task) {
      if (_selectedStatus != null && task.status != _selectedStatus) {
        return false;
      }
      if (_selectedCategory != null && task.category != _selectedCategory) {
        return false;
      }
      if (_searchQuery.trim().isNotEmpty) {
        final q = _searchQuery.toLowerCase();
        final matches = task.title.toLowerCase().contains(q) ||
            task.subject.toLowerCase().contains(q) ||
            task.description.toLowerCase().contains(q);
        if (!matches) return false;
      }
      return true;
    }).toList();
  }

  Future<void> loadTasks() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final fetched = await apiClient.fetchTasks();
      _tasks = _reconcileOverdue(fetched);
      _isOfflineMode = false;
      await localStorage.cacheTasks(_tasks);
    } catch (_) {
      final cached = await localStorage.getCachedTasks();
      _tasks = _reconcileOverdue(cached);
      _isOfflineMode = true;
      _errorMessage = 'Offline mode: showing locally cached SQLite tasks.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  List<TaskModel> _reconcileOverdue(List<TaskModel> items) {
    final now = DateTime.now();
    return items.map((task) {
      if (task.status != 'Completed' && task.deadline != null) {
        final dt = DateTime.tryParse(task.deadline!);
        if (dt != null &&
            dt.isBefore(now) &&
            (task.status == 'Not Started' || task.status == 'In Progress')) {
          return task.copyWith(status: 'Overdue');
        }
      }
      return task;
    }).toList();
  }

  Future<void> createTask(Map<String, dynamic> payload) async {
    try {
      final created = await apiClient.createTask(payload);
      _tasks = [created, ..._tasks];
      await localStorage.upsertTask(created);
      _isOfflineMode = false;
    } catch (_) {
      final nowIso = DateTime.now().toUtc().toIso8601String();
      final localTask = TaskModel(
        id: 'local-${DateTime.now().millisecondsSinceEpoch}',
        title: payload['title'] as String,
        subject: (payload['subject'] as String?) ?? 'General',
        description: (payload['description'] as String?) ?? '',
        deadline: payload['deadline'] as String?,
        category: (payload['category'] as String?) ?? 'Other',
        priority: (payload['priority'] as String?) ?? 'Medium',
        status: (payload['status'] as String?) ?? 'Not Started',
        source: (payload['source'] as String?) ?? 'Manual',
        sourceReference: payload['source_reference'] as String?,
        confidence: ((payload['confidence'] as num?) ?? 1.0).toDouble(),
        createdAt: nowIso,
        updatedAt: nowIso,
      );
      _tasks = _reconcileOverdue([localTask, ..._tasks]);
      await localStorage.upsertTask(localTask);
      _isOfflineMode = true;
    }
    notifyListeners();
  }

  Future<void> updateTask(String id, Map<String, dynamic> payload) async {
    try {
      final updated = await apiClient.updateTask(id, payload);
      _tasks = _tasks.map((t) => t.id == id ? updated : t).toList();
      await localStorage.upsertTask(updated);
      _isOfflineMode = false;
    } catch (_) {
      final idx = _tasks.indexWhere((t) => t.id == id);
      if (idx != -1) {
        final existing = _tasks[idx];
        final updated = existing.copyWith(
          title: payload['title'] as String?,
          subject: payload['subject'] as String?,
          description: payload['description'] as String?,
          deadline: payload['deadline'] as String?,
          clearDeadline: (payload['clear_deadline'] as bool?) ?? false,
          category: payload['category'] as String?,
          priority: payload['priority'] as String?,
          status: payload['status'] as String?,
          updatedAt: DateTime.now().toUtc().toIso8601String(),
        );
        _tasks[idx] = updated;
        await localStorage.upsertTask(updated);
      }
      _isOfflineMode = true;
    }
    notifyListeners();
  }

  Future<void> toggleComplete(TaskModel task) async {
    final nextStatus = task.isCompleted ? 'Not Started' : 'Completed';
    if (!task.isCompleted) {
      try {
        final updated = await apiClient.completeTask(task.id);
        _tasks = _tasks.map((t) => t.id == task.id ? updated : t).toList();
        await localStorage.upsertTask(updated);
        notifyListeners();
        return;
      } catch (_) {
        // Fallback to local update below
      }
    }
    await updateTask(task.id, {'status': nextStatus});
  }

  Future<void> deleteTask(String id) async {
    try {
      await apiClient.deleteTask(id);
    } catch (_) {
      _isOfflineMode = true;
    }
    _tasks.removeWhere((t) => t.id == id);
    await localStorage.deleteTask(id);
    notifyListeners();
  }

  Future<void> seedDemoTasks() async {
    try {
      await apiClient.seedDemoTasks();
      await loadTasks();
    } catch (_) {
      if (_tasks.isEmpty) {
        final now = DateTime.now();
        final demoItems = [
          TaskModel(
            id: 'mock-1',
            title: 'DBMS Normalization & ER Diagram Assignment',
            subject: 'DBMS',
            description: 'Submit BCNF schema and ER diagram PDF.',
            deadline: now.add(const Duration(hours: 5)).toUtc().toIso8601String(),
            category: 'Assignment',
            priority: 'High',
            status: 'In Progress',
            source: 'Google Classroom',
            sourceReference: 'mock://classroom/cs301',
            confidence: 0.96,
            createdAt: now.toUtc().toIso8601String(),
            updatedAt: now.toUtc().toIso8601String(),
          ),
          TaskModel(
            id: 'mock-2',
            title: 'CN Socket Programming Lab Record',
            subject: 'CN',
            description: 'Complete TCP/UDP observations.',
            deadline: now.add(const Duration(days: 1, hours: 3)).toUtc().toIso8601String(),
            category: 'Lab Record',
            priority: 'High',
            status: 'Not Started',
            source: 'Gmail',
            sourceReference: 'mock://gmail/cn-lab',
            confidence: 0.91,
            createdAt: now.toUtc().toIso8601String(),
            updatedAt: now.toUtc().toIso8601String(),
          ),
          TaskModel(
            id: 'mock-3',
            title: 'Semester Fee Payment',
            subject: 'Administration',
            description: 'Pay tuition fee before fine applies.',
            deadline: now.subtract(const Duration(days: 1)).toUtc().toIso8601String(),
            category: 'Fee Payment',
            priority: 'High',
            status: 'Overdue',
            source: 'Gmail',
            sourceReference: 'mock://gmail/fee',
            confidence: 0.89,
            createdAt: now.toUtc().toIso8601String(),
            updatedAt: now.toUtc().toIso8601String(),
          ),
        ];
        _tasks = demoItems;
        await localStorage.cacheTasks(demoItems);
        _isOfflineMode = true;
        notifyListeners();
      }
    }
  }

  Future<void> loadPendingReviews() async {
    try {
      _pendingReviews = await apiClient.fetchPendingReviews();
      notifyListeners();
    } catch (_) {
      // Keep existing list if backend is offline
    }
  }

  Future<ExtractionResultModel?> extractFromAnnouncement(
    String text, {
    String source = 'AI Text',
    String timezone = 'Asia/Kolkata',
  }) async {
    _isExtracting = true;
    _errorMessage = null;
    notifyListeners();
    try {
      final result = await apiClient.extractFromText(
        text: text,
        source: source,
        timezone: timezone,
      );
      _lastExtraction = result;
      await loadTasks();
      await loadPendingReviews();
      return result;
    } catch (e) {
      _errorMessage = 'AI extraction requires a reachable FastAPI backend.';
      return null;
    } finally {
      _isExtracting = false;
      notifyListeners();
    }
  }

  Future<bool> confirmReview(
    String reviewId,
    Map<String, dynamic> edits,
  ) async {
    try {
      final created = await apiClient.confirmReview(reviewId, edits);
      _pendingReviews.removeWhere((r) => r.id == reviewId);
      _tasks = [created, ..._tasks];
      await localStorage.upsertTask(created);
      notifyListeners();
      return true;
    } catch (_) {
      return false;
    }
  }

  Future<bool> dismissReview(String reviewId) async {
    try {
      await apiClient.dismissReview(reviewId);
      _pendingReviews.removeWhere((r) => r.id == reviewId);
      notifyListeners();
      return true;
    } catch (_) {
      return false;
    }
  }
}
