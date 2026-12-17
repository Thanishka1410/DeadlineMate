import 'package:deadlinemate_ai/models/task_model.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('TaskModel serializes and deserializes cleanly', () {
    final json = {
      'id': 't-1',
      'title': 'DBMS Assignment',
      'subject': 'DBMS',
      'description': 'Submit ER diagram',
      'deadline': '2026-12-20T18:00:00Z',
      'category': 'Assignment',
      'priority': 'High',
      'status': 'Not Started',
      'source': 'Gmail',
      'source_reference': 'gmail://123',
      'confidence': 0.96,
      'created_at': '2026-12-17T10:00:00Z',
      'updated_at': '2026-12-17T10:00:00Z',
    };

    final model = TaskModel.fromJson(json);
    expect(model.title, 'DBMS Assignment');
    expect(model.subject, 'DBMS');
    expect(model.confidence, 0.96);
    expect(model.isCompleted, false);
    expect(model.toJson()['id'], 't-1');
  });
}
