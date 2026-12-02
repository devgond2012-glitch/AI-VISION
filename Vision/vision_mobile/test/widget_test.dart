import 'package:flutter_test/flutter_test.dart';
import 'package:vision_mobile/main.dart';

void main() {
  testWidgets('Vision app loads', (tester) async {
    await tester.pumpWidget(const VisionApp());

    expect(find.text('VISION'), findsOneWidget);
  });
}
