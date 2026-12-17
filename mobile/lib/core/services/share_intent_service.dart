import 'dart:async';
import 'dart:io';

import 'package:deadlinemate_ai/core/services/api_client.dart';
import 'package:deadlinemate_ai/models/extraction_models.dart';
import 'package:flutter/foundation.dart';
import 'package:google_mlkit_text_recognition/google_mlkit_text_recognition.dart';
import 'package:receive_sharing_intent/receive_sharing_intent.dart';

class SharePayload {
  final String? text;
  final File? file;
  final bool isPdf;
  final bool isImage;

  const SharePayload({
    this.text,
    this.file,
    this.isPdf = false,
    this.isImage = false,
  });
}

/// Handles Android Share Intent streams (WhatsApp text, PDFs, and screenshots)
/// and runs on-device Google ML Kit OCR on shared/picked images.
class ShareIntentService {
  final ApiClient apiClient;
  StreamSubscription<List<SharedMediaFile>>? _mediaSub;

  ShareIntentService({required this.apiClient});

  void startListening(void Function(SharePayload payload) onShared) {
    _mediaSub = ReceiveSharingIntent.instance.getMediaStream().listen(
      (files) => _handleSharedFiles(files, onShared),
      onError: (err) {
        if (kDebugMode) {
          debugPrint('ShareIntent stream error: $err');
        }
      },
    );

    ReceiveSharingIntent.instance.getInitialMedia().then((files) {
      if (files.isNotEmpty) {
        _handleSharedFiles(files, onShared);
        ReceiveSharingIntent.instance.reset();
      }
    });
  }

  void _handleSharedFiles(
    List<SharedMediaFile> files,
    void Function(SharePayload payload) onShared,
  ) {
    for (final item in files) {
      if (item.type == SharedMediaType.text || item.type == SharedMediaType.url) {
        onShared(SharePayload(text: item.path));
      } else if (item.type == SharedMediaType.image) {
        onShared(SharePayload(file: File(item.path), isImage: true));
      } else if (item.path.toLowerCase().endsWith('.pdf')) {
        onShared(SharePayload(file: File(item.path), isPdf: true));
      }
    }
  }

  Future<String> recognizeImageWithMlKit(File imageFile) async {
    final recognizer = TextRecognizer(script: TextRecognitionScript.latin);
    try {
      final inputImage = InputImage.fromFile(imageFile);
      final recognized = await recognizer.processImage(inputImage);
      return recognized.text.trim();
    } finally {
      await recognizer.close();
    }
  }

  Future<ExtractionResultModel> processSharedText(
    String text, {
    String source = 'WhatsApp Share',
    String timezone = 'Asia/Kolkata',
  }) {
    return apiClient.extractFromText(
      text: text,
      source: source,
      timezone: timezone,
    );
  }

  void dispose() {
    _mediaSub?.cancel();
  }
}
