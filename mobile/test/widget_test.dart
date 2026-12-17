import 'package:deadlinemate_ai/shared/widgets/priority_badge.dart';
import 'package:deadlinemate_ai/shared/widgets/status_chip.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('PriorityBadge and StatusChip render labels', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Row(
            children: [
              PriorityBadge(priority: 'High'),
              StatusChip(status: 'Overdue'),
            ],
          ),
        ),
      ),
    );

    expect(find.text('High'), findsOneWidget);
    expect(find.text('Overdue'), findsOneWidget);
  });
}
