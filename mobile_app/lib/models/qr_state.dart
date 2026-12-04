import '../utils/json_utils.dart';

/// État du QR dynamique d'une séance (`qr_payload`), rotation de 10 s.
class QrState {
  const QrState({
    required this.token,
    required this.slot,
    required this.expiresIn,
    required this.rotationSeconds,
    required this.registered,
    required this.moduleLabel,
    required this.groupLabel,
    this.svg,
  });

  final String token;
  final String slot;
  final int expiresIn;
  final int rotationSeconds;
  final int registered;
  final String moduleLabel;
  final String groupLabel;
  final String? svg;

  bool get hasImage => svg != null && svg!.trim().isNotEmpty;

  factory QrState.fromJson(Map<String, dynamic> json) => QrState(
        token: (json['token'] ?? '').toString(),
        slot: (json['slot'] ?? '').toString(),
        expiresIn: asInt(json['expires_in']),
        rotationSeconds: asInt(json['rotation_seconds'], 10),
        registered: asInt(json['registered']),
        moduleLabel: (json['module_label'] ?? '').toString(),
        groupLabel: (json['group_label'] ?? '').toString(),
        svg: json['svg']?.toString(),
      );
}

/// Résultat d'un scan étudiant (`POST /api/v1/attendance/qr/scan/`).
class ScanResult {
  const ScanResult({
    required this.recordId,
    required this.status,
    required this.method,
    required this.registered,
    required this.moduleLabel,
    required this.groupLabel,
    this.markedAt,
  });

  final int recordId;
  final String status;
  final String method;
  final int registered;
  final String moduleLabel;
  final String groupLabel;
  final DateTime? markedAt;

  factory ScanResult.fromJson(Map<String, dynamic> json) => ScanResult(
        recordId: asInt(json['record_id']),
        status: (json['status'] ?? '').toString(),
        method: (json['method'] ?? '').toString(),
        registered: asInt(json['registered']),
        moduleLabel: (json['module_label'] ?? '').toString(),
        groupLabel: (json['group_label'] ?? '').toString(),
        markedAt: asDate(json['marked_at']),
      );
}
