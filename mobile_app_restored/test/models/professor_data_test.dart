import 'package:flutter_test/flutter_test.dart';
import 'package:r2_mobile/models/professor_data.dart';

void main() {
  test('RollCallSheet reads the server QR expiry and supports older responses',
      () {
    final sheet = RollCallSheet.fromJson(<String, dynamic>{
      'attendance_session_id': 3,
      'session_id': 8,
      'group': <String, dynamic>{},
      'qr': <String, dynamic>{
        'token': '3.123.signature',
        'rotation_seconds': 10,
        'expires_in': 2,
      },
      'students': <dynamic>[],
      'counts': <String, dynamic>{},
      'is_open': true,
    });
    final olderResponse = RollCallSheet.fromJson(<String, dynamic>{
      'qr': <String, dynamic>{'rotation_seconds': 10},
    });

    expect(sheet.token, '3.123.signature');
    expect(sheet.expiresInSeconds, 2);
    expect(olderResponse.expiresInSeconds, 10);
  });
}
