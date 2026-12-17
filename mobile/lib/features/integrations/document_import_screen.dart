import 'dart:io';

import 'package:deadlinemate_ai/core/services/share_intent_service.dart';
import 'package:deadlinemate_ai/features/dashboard/dashboard_provider.dart';
import 'package:deadlinemate_ai/features/tasks/tasks_provider.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class DocumentImportScreen extends StatefulWidget {
  final SharePayload? initialShare;

  const DocumentImportScreen({super.key, this.initialShare});

  @override
  State<DocumentImportScreen> createState() => _DocumentImportScreenState();
}

class _DocumentImportScreenState extends State<DocumentImportScreen> {
  final _textController = TextEditingController();
  bool _processing = false;
  String? _statusMessage;
  String? _extractedPreview;

  @override
  void initState() {
    super.initState();
    if (widget.initialShare?.text != null) {
      _textController.text = widget.initialShare!.text!;
    } else if (widget.initialShare?.file != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _processFile(widget.initialShare!.file!, widget.initialShare!.isImage);
      });
    }
  }

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  Future<void> _pickFile({required bool isImage}) async {
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: isImage ? ['png', 'jpg', 'jpeg', 'webp'] : ['pdf'],
    );
    if (result == null || result.files.single.path == null) return;
    await _processFile(File(result.files.single.path!), isImage);
  }

  Future<void> _processFile(File file, bool isImage) async {
    setState(() {
      _processing = true;
      _statusMessage = isImage
          ? 'Running on-device Google ML Kit OCR...'
          : 'Uploading PDF to PyMuPDF extractor...';
    });

    final tasks = context.read<TasksProvider>();
    final dashboard = context.read<DashboardProvider>();

    try {
      if (isImage) {
        final shareService = ShareIntentService(apiClient: tasks.apiClient);
        final ocrText = await shareService.recognizeImageWithMlKit(file);
        if (ocrText.isNotEmpty) {
          _extractedPreview = ocrText;
          final res = await tasks.apiClient.extractFromText(
            text: ocrText,
            source: 'Image OCR',
          );
          await tasks.loadTasks();
          await tasks.loadPendingReviews();
          await dashboard.loadDashboard(tasks.allTasks);
          _statusMessage =
              'ML Kit OCR extracted ${res.tasks.length} task(s) (${res.autoSavedCount} auto-saved).';
        } else {
          // Fallback to server-side upload if ML Kit saw no text
          final docRes = await tasks.apiClient.uploadDocument(file);
          _extractedPreview = docRes['extracted_text'] as String?;
          await tasks.loadTasks();
          await tasks.loadPendingReviews();
          await dashboard.loadDashboard(tasks.allTasks);
          _statusMessage = 'Processed image via server endpoint.';
        }
      } else {
        final docRes = await tasks.apiClient.uploadDocument(file);
        _extractedPreview = docRes['extracted_text'] as String?;
        await tasks.loadTasks();
        await tasks.loadPendingReviews();
        await dashboard.loadDashboard(tasks.allTasks);
        _statusMessage =
            'Extracted ${docRes['page_count']} PDF page(s) with PyMuPDF.';
      }
    } catch (e) {
      _statusMessage = 'Import failed (ensure FastAPI backend is reachable): $e';
    } finally {
      if (mounted) setState(() => _processing = false);
    }
  }

  Future<void> _processSharedText() async {
    final text = _textController.text.trim();
    if (text.length < 3) return;
    setState(() {
      _processing = true;
      _statusMessage = 'Analyzing shared WhatsApp/notice text...';
    });
    final tasks = context.read<TasksProvider>();
    final dashboard = context.read<DashboardProvider>();
    try {
      final res = await tasks.extractFromAnnouncement(
        text,
        source: 'WhatsApp Share',
      );
      await dashboard.loadDashboard(tasks.allTasks);
      _extractedPreview = text;
      _statusMessage = res != null
          ? 'Detected ${res.tasks.length} task(s): ${res.autoSavedCount} saved, ${res.reviewRequiredCount + res.needsInputCount} for review.'
          : 'Unable to reach backend.';
    } finally {
      if (mounted) setState(() => _processing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Import PDF, Image & Share')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: _processing ? null : () => _pickFile(isImage: false),
                  icon: const Icon(Icons.picture_as_pdf_outlined),
                  label: const Text('Import PDF'),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: FilledButton.tonalIcon(
                  onPressed: _processing ? null : () => _pickFile(isImage: true),
                  icon: const Icon(Icons.image_search_outlined),
                  label: const Text('Scan Image'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'WhatsApp / Shared Message Text',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                  ),
                  const SizedBox(height: 8),
                  TextField(
                    controller: _textController,
                    maxLines: 4,
                    decoration: const InputDecoration(
                      hintText: 'Shared WhatsApp announcement text appears here...',
                    ),
                  ),
                  const SizedBox(height: 12),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      onPressed: _processing ? null : _processSharedText,
                      child: const Text('Extract Deadlines'),
                    ),
                  ),
                ],
              ),
            ),
          ),
          if (_processing) ...[
            const SizedBox(height: 16),
            const LinearProgressIndicator(),
          ],
          if (_statusMessage != null) ...[
            const SizedBox(height: 14),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Text(_statusMessage!),
              ),
            ),
          ],
          if (_extractedPreview != null) ...[
            const SizedBox(height: 14),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Original Source Text (Verification)',
                      style: TextStyle(fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 6),
                    Text(_extractedPreview!),
                  ],
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
