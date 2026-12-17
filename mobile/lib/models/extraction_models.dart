class ExtractionCandidateModel {
  final String title;
  final String subject;
  final String description;
  final String category;
  final String? deadline;
  final String? rawDeadlineText;
  final String priority;
  final double rawConfidence;
  final double confidence;
  final String confidenceTier;
  final String actionTaken;
  final String? savedTaskId;
  final String? reviewId;
  final String? ambiguityNotes;

  const ExtractionCandidateModel({
    required this.title,
    required this.subject,
    required this.description,
    required this.category,
    required this.deadline,
    required this.rawDeadlineText,
    required this.priority,
    required this.rawConfidence,
    required this.confidence,
    required this.confidenceTier,
    required this.actionTaken,
    required this.savedTaskId,
    required this.reviewId,
    required this.ambiguityNotes,
  });

  factory ExtractionCandidateModel.fromJson(Map<String, dynamic> json) {
    return ExtractionCandidateModel(
      title: json['title'] as String,
      subject: (json['subject'] as String?) ?? 'General',
      description: (json['description'] as String?) ?? '',
      category: (json['category'] as String?) ?? 'Other',
      deadline: json['deadline'] as String?,
      rawDeadlineText: json['raw_deadline_text'] as String?,
      priority: (json['priority'] as String?) ?? 'Medium',
      rawConfidence: ((json['raw_confidence'] as num?) ?? 0.5).toDouble(),
      confidence: ((json['confidence'] as num?) ?? 0.5).toDouble(),
      confidenceTier: (json['confidence_tier'] as String?) ?? 'medium',
      actionTaken: (json['action_taken'] as String?) ?? 'review_required',
      savedTaskId: json['saved_task_id'] as String?,
      reviewId: json['review_id'] as String?,
      ambiguityNotes: json['ambiguity_notes'] as String?,
    );
  }
}

class ExtractionResultModel {
  final List<ExtractionCandidateModel> tasks;
  final int autoSavedCount;
  final int reviewRequiredCount;
  final int needsInputCount;
  final String modelUsed;
  final bool usedMock;

  const ExtractionResultModel({
    required this.tasks,
    required this.autoSavedCount,
    required this.reviewRequiredCount,
    required this.needsInputCount,
    required this.modelUsed,
    required this.usedMock,
  });

  factory ExtractionResultModel.fromJson(Map<String, dynamic> json) {
    return ExtractionResultModel(
      tasks: (json['tasks'] as List<dynamic>)
          .map((e) => ExtractionCandidateModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      autoSavedCount: (json['auto_saved_count'] as num).toInt(),
      reviewRequiredCount: (json['review_required_count'] as num).toInt(),
      needsInputCount: (json['needs_input_count'] as num).toInt(),
      modelUsed: (json['model_used'] as String?) ?? 'unknown',
      usedMock: (json['used_mock'] as bool?) ?? false,
    );
  }
}

class ExtractionReviewModel {
  final String id;
  final String title;
  final String subject;
  final String description;
  final String? deadline;
  final String category;
  final String priority;
  final String source;
  final String? sourceReference;
  final double confidence;
  final String confidenceTier;
  final String? ambiguityNotes;
  final String rawExcerpt;
  final String reviewStatus;
  final String createdAt;

  const ExtractionReviewModel({
    required this.id,
    required this.title,
    required this.subject,
    required this.description,
    required this.deadline,
    required this.category,
    required this.priority,
    required this.source,
    required this.sourceReference,
    required this.confidence,
    required this.confidenceTier,
    required this.ambiguityNotes,
    required this.rawExcerpt,
    required this.reviewStatus,
    required this.createdAt,
  });

  factory ExtractionReviewModel.fromJson(Map<String, dynamic> json) {
    return ExtractionReviewModel(
      id: json['id'] as String,
      title: json['title'] as String,
      subject: (json['subject'] as String?) ?? 'General',
      description: (json['description'] as String?) ?? '',
      deadline: json['deadline'] as String?,
      category: (json['category'] as String?) ?? 'Other',
      priority: (json['priority'] as String?) ?? 'Medium',
      source: (json['source'] as String?) ?? 'AI Text',
      sourceReference: json['source_reference'] as String?,
      confidence: ((json['confidence'] as num?) ?? 0.5).toDouble(),
      confidenceTier: (json['confidence_tier'] as String?) ?? 'medium',
      ambiguityNotes: json['ambiguity_notes'] as String?,
      rawExcerpt: (json['raw_excerpt'] as String?) ?? '',
      reviewStatus: (json['review_status'] as String?) ?? 'pending',
      createdAt: json['created_at'] as String,
    );
  }
}
