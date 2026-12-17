import 'package:deadlinemate_ai/core/services/api_client.dart';
import 'package:flutter/foundation.dart';

class IntegrationItem {
  final String id;
  final String name;
  final String description;
  final String statusLabel;
  final String? lastResult;

  const IntegrationItem({
    required this.id,
    required this.name,
    required this.description,
    required this.statusLabel,
    this.lastResult,
  });

  IntegrationItem copyWith({String? statusLabel, String? lastResult}) {
    return IntegrationItem(
      id: id,
      name: name,
      description: description,
      statusLabel: statusLabel ?? this.statusLabel,
      lastResult: lastResult ?? this.lastResult,
    );
  }
}

class IntegrationsProvider extends ChangeNotifier {
  final ApiClient? apiClient;

  IntegrationsProvider({this.apiClient});

  bool _syncing = false;
  bool get isSyncing => _syncing;

  List<IntegrationItem> _items = const [
    IntegrationItem(
      id: 'gmail',
      name: 'Gmail (Google OAuth 2.0)',
      description: 'Read-only academic announcement sync with deduplication.',
      statusLabel: 'OAuth or Mock Sync',
    ),
    IntegrationItem(
      id: 'google_classroom',
      name: 'Google Classroom',
      description: 'Sync coursework titles, courses, and official due dates.',
      statusLabel: 'OAuth or Mock Sync',
    ),
    IntegrationItem(
      id: 'share_intent',
      name: 'Share Intent, PDF & Image OCR',
      description: 'Import WhatsApp text, multi-page PDFs (PyMuPDF), and ML Kit OCR images.',
      statusLabel: 'Ready',
    ),
  ];

  List<IntegrationItem> get items => _items;

  Future<String> syncProvider(String id) async {
    if (apiClient == null) return 'API client unavailable';
    _syncing = true;
    notifyListeners();
    try {
      if (id == 'gmail') {
        final res = await apiClient!.syncGmail();
        final summary =
            'Scanned ${res['emails_scanned']} email(s), created ${res['tasks_created']} task(s), '
            'skipped ${res['duplicates_skipped']} duplicate(s)'
            '${res['used_mock'] == true ? ' (Mock Mode)' : ''}.';
        _updateItem(id, res['used_mock'] == true ? 'Mock Connected' : 'Connected', summary);
        return summary;
      } else if (id == 'google_classroom') {
        final res = await apiClient!.syncClassroom();
        final summary =
            'Scanned ${res['courses_scanned']} course(s), created ${res['tasks_created']}, '
            'updated ${res['tasks_updated']}, skipped ${res['duplicates_skipped']} duplicate(s)'
            '${res['used_mock'] == true ? ' (Mock Mode)' : ''}.';
        _updateItem(id, res['used_mock'] == true ? 'Mock Connected' : 'Connected', summary);
        return summary;
      }
      return 'Ready';
    } catch (e) {
      return 'Sync failed (is FastAPI running?): $e';
    } finally {
      _syncing = false;
      notifyListeners();
    }
  }

  void _updateItem(String id, String status, String result) {
    _items = _items
        .map((it) => it.id == id ? it.copyWith(statusLabel: status, lastResult: result) : it)
        .toList();
  }
}
