class TaskModel {
  final String id;
  final String title;
  final String subject;
  final String description;
  final String? deadline;
  final String category;
  final String priority;
  final String status;
  final String source;
  final String? sourceReference;
  final double confidence;
  final String createdAt;
  final String updatedAt;

  const TaskModel({
    required this.id,
    required this.title,
    required this.subject,
    required this.description,
    required this.deadline,
    required this.category,
    required this.priority,
    required this.status,
    required this.source,
    required this.sourceReference,
    required this.confidence,
    required this.createdAt,
    required this.updatedAt,
  });

  factory TaskModel.fromJson(Map<String, dynamic> json) {
    return TaskModel(
      id: json['id'] as String,
      title: json['title'] as String,
      subject: (json['subject'] as String?) ?? 'General',
      description: (json['description'] as String?) ?? '',
      deadline: json['deadline'] as String?,
      category: (json['category'] as String?) ?? 'Other',
      priority: (json['priority'] as String?) ?? 'Medium',
      status: (json['status'] as String?) ?? 'Not Started',
      source: (json['source'] as String?) ?? 'Manual',
      sourceReference: json['source_reference'] as String?,
      confidence: ((json['confidence'] as num?) ?? 1.0).toDouble(),
      createdAt: json['created_at'] as String,
      updatedAt: json['updated_at'] as String,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'title': title,
      'subject': subject,
      'description': description,
      'deadline': deadline,
      'category': category,
      'priority': priority,
      'status': status,
      'source': source,
      'source_reference': sourceReference,
      'confidence': confidence,
      'created_at': createdAt,
      'updated_at': updatedAt,
    };
  }

  TaskModel copyWith({
    String? title,
    String? subject,
    String? description,
    String? deadline,
    bool clearDeadline = false,
    String? category,
    String? priority,
    String? status,
    String? source,
    String? sourceReference,
    double? confidence,
    String? updatedAt,
  }) {
    return TaskModel(
      id: id,
      title: title ?? this.title,
      subject: subject ?? this.subject,
      description: description ?? this.description,
      deadline: clearDeadline ? null : (deadline ?? this.deadline),
      category: category ?? this.category,
      priority: priority ?? this.priority,
      status: status ?? this.status,
      source: source ?? this.source,
      sourceReference: sourceReference ?? this.sourceReference,
      confidence: confidence ?? this.confidence,
      createdAt: createdAt,
      updatedAt: updatedAt ?? this.updatedAt,
    );
  }

  bool get isCompleted => status == 'Completed';
  bool get isOverdue => status == 'Overdue';
}
