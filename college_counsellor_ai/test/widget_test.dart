// Smoke test for the College Counsellor app.

import 'package:flutter_test/flutter_test.dart';

import 'package:college_counsellor_ai/main.dart';

void main() {
  testWidgets('shows the start-call screen on launch', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const CounsellorApp());

    // The idle screen invites the user to start a call with the counsellor.
    expect(find.text('Start call'), findsOneWidget);
    expect(find.textContaining('Admissions'), findsWidgets);
  });
}
