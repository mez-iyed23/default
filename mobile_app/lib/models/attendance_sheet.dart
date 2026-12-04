import '../utils/json_utils.dart';

/// Feuille de présence d'une séance (`AttendanceSessionSerializer`).
class AttendanceSheet {
  const AttendanceSheet({
    required this.id,
    required this.moduleLabel,
    required this.groupLabel,
    required this.teacherName,
    required this.status,
    required this.method,
    required this.isOpen,
    required this.qrActive,
    this.sessionDate,
  });

  final int id;
  final String moduleLabel;
  final String groupLabel;
  final String teacherName;
  final String status;
  final String method;
  final bool isOpen;
  final bool qrActive;
  final DateTime? sessionDate;

  factory AttendanceSheet.fromJson(Map<String, dynamic> json) => AttendanceSheet(
        id: asInt(json['id']),
        moduleLabel: (json['module_label'] ?? '').toString(),
        groupLabel: (json['group_label'] ?? '').toString(),
        teacherName: (json['teacher_name'] ?? '').toString(),
        status: (json['status'] ?? '').toString(),
        method: (json['method'] ?? '').toString(),
        isOpen: asBool(json['is_open']),
        qrActive: asBool(json['qr_active']),
        sessionDate: asDate(json['session_date']),
      );
}
