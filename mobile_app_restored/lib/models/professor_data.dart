import '../utils/json_utils.dart';

/// Séance enseignée : « أين، من، ومتى ».
class TeachingSession {
  const TeachingSession({
    required this.id,
    required this.moduleCode,
    required this.moduleName,
    required this.typeLabel,
    required this.when,
    required this.where,
    required this.roomCode,
    required this.specialty,
    required this.section,
    required this.group,
    required this.level,
    required this.weekdayLabel,
    required this.startTime,
    required this.endTime,
    required this.status,
    this.date,
  });

  final int id;
  final String moduleCode;
  final String moduleName;
  final String typeLabel;
  final String when;
  final String where;
  final String roomCode;
  final String specialty;
  final String section;
  final String group;
  final int level;
  final String weekdayLabel;
  final String startTime;
  final String endTime;
  final String status;
  final DateTime? date;

  String get who {
    final groupLabel = group.isEmpty ? 'الدفعة كاملة' : 'فوج $group';
    return '$specialty — $section — $groupLabel — $typeLabel';
  }

  bool get isToday {
    final day = date;
    if (day == null) {
      return false;
    }
    final now = DateTime.now();
    return day.year == now.year && day.month == now.month && day.day == now.day;
  }

  factory TeachingSession.fromJson(Map<String, dynamic> json) => TeachingSession(
        id: asInt(json['id']),
        moduleCode: (json['module_code'] ?? '').toString(),
        moduleName: (json['module_name'] ?? '').toString(),
        typeLabel: (json['session_type_label'] ?? '').toString(),
        when: (json['when'] ?? '').toString(),
        where: (json['where'] ?? '').toString(),
        roomCode: (json['room_code'] ?? '').toString(),
        specialty: (json['specialty'] ?? '').toString(),
        section: (json['section'] ?? '').toString(),
        group: (json['group'] ?? '').toString(),
        level: asInt(json['level']),
        weekdayLabel: (json['weekday_label'] ?? '').toString(),
        startTime: _shortTime(json['start_time']),
        endTime: _shortTime(json['end_time']),
        status: (json['status'] ?? '').toString(),
        date: asDate(json['date']),
      );
}

/// Alerte du délai de kachf el-ghiyab (15 minutes + 5 minutes de grâce).
class DeadlineAlert {
  const DeadlineAlert({
    required this.sessionId,
    required this.moduleLabel,
    required this.groupLabel,
    required this.message,
    required this.remainingSeconds,
    required this.graceRemainingSeconds,
    required this.stage,
    required this.where,
  });

  final int sessionId;
  final String moduleLabel;
  final String groupLabel;
  final String message;
  final int remainingSeconds;
  final int graceRemainingSeconds;
  final String stage;
  final String where;

  bool get isOverdue => stage.toUpperCase() == 'OVERDUE';

  factory DeadlineAlert.fromJson(Map<String, dynamic> json) => DeadlineAlert(
        sessionId: asInt(json['session_id']),
        moduleLabel: (json['module_label'] ?? '').toString(),
        groupLabel: (json['group_label'] ?? '').toString(),
        message: (json['message'] ?? '').toString(),
        remainingSeconds: asInt(json['remaining_seconds']),
        graceRemainingSeconds: asInt(json['grace_remaining_seconds']),
        stage: (json['stage'] ?? '').toString(),
        where: (json['where'] ?? '').toString(),
      );
}

class ProfessorSchedule {
  const ProfessorSchedule({
    required this.profile,
    required this.sessions,
    required this.deadlines,
  });

  final Map<String, dynamic> profile;
  final List<TeachingSession> sessions;
  final List<DeadlineAlert> deadlines;

  factory ProfessorSchedule.fromJson(Map<String, dynamic> json) =>
      ProfessorSchedule(
        profile: asStringMap(json['professor']),
        sessions: asList(json['sessions'])
            .map((item) => TeachingSession.fromJson(asStringMap(item)))
            .toList(),
        deadlines: asList(json['deadlines'])
            .map((item) => DeadlineAlert.fromJson(asStringMap(item)))
            .toList(),
      );
}

class RollCallStudent {
  const RollCallStudent({
    required this.studentId,
    required this.matricule,
    required this.name,
    required this.status,
    required this.unjustifiedCount,
    required this.atRisk,
    required this.exclusionLabel,
  });

  final int studentId;
  final String matricule;
  final String name;
  final String status;
  final int unjustifiedCount;
  final bool atRisk;
  final String exclusionLabel;

  bool get isPresent => status.toUpperCase() == 'PRESENT';
  bool get isAbsent => status.toUpperCase() == 'ABSENT';

  RollCallStudent copyWith({String? status}) => RollCallStudent(
        studentId: studentId,
        matricule: matricule,
        name: name,
        status: status ?? this.status,
        unjustifiedCount: unjustifiedCount,
        atRisk: atRisk,
        exclusionLabel: exclusionLabel,
      );

  factory RollCallStudent.fromJson(Map<String, dynamic> json) =>
      RollCallStudent(
        studentId: asInt(json['student_id']),
        matricule: (json['matricule'] ?? '').toString(),
        name: (json['name'] ?? '').toString(),
        status: (json['status'] ?? '').toString(),
        unjustifiedCount: asInt(json['unjustified_count']),
        atRisk: asBool(json['at_exclusion_risk']),
        exclusionLabel: (json['exclusion_label'] ?? '').toString(),
      );
}

class RollCallSheet {
  const RollCallSheet({
    required this.attendanceSessionId,
    required this.sessionId,
    required this.moduleLabel,
    required this.groupLabel,
    required this.specialty,
    required this.section,
    required this.group,
    required this.token,
    required this.rotationSeconds,
    required this.expiresInSeconds,
    required this.fromSvg,
    required this.students,
    required this.total,
    required this.present,
    required this.absent,
    required this.pending,
    required this.atRisk,
    required this.isOpen,
  });

  final int attendanceSessionId;
  final int sessionId;
  final String moduleLabel;
  final String groupLabel;
  final String specialty;
  final String section;
  final String group;
  final String token;
  final int rotationSeconds;
  final int expiresInSeconds;
  final String fromSvg;
  final List<RollCallStudent> students;
  final int total;
  final int present;
  final int absent;
  final int pending;
  final int atRisk;
  final bool isOpen;

  factory RollCallSheet.fromJson(Map<String, dynamic> json) {
    final group = asStringMap(json['group']);
    final counts = asStringMap(json['counts']);
    final qr = asStringMap(json['qr']);
    return RollCallSheet(
      attendanceSessionId: asInt(json['attendance_session_id']),
      sessionId: asInt(json['session_id']),
      moduleLabel: (json['module_label'] ?? '').toString(),
      groupLabel: (json['group_label'] ?? '').toString(),
      specialty: (group['specialty'] ?? '').toString(),
      section: (group['section'] ?? '').toString(),
      group: (group['group'] ?? '').toString(),
      token: (qr['token'] ?? '').toString(),
      rotationSeconds: asInt(qr['rotation_seconds'], 10),
      expiresInSeconds: asInt(
        qr['expires_in'],
        asInt(qr['rotation_seconds'], 10),
      ),
      fromSvg: (qr['svg'] ?? '').toString(),
      students: asList(json['students'])
          .map((item) => RollCallStudent.fromJson(asStringMap(item)))
          .toList(),
      total: asInt(counts['total']),
      present: asInt(counts['present']),
      absent: asInt(counts['absent']),
      pending: asInt(counts['pending']),
      atRisk: asInt(counts['at_risk']),
      isOpen: asBool(json['is_open']),
    );
  }
}

/// Feuille d'appel passée (historique).
class HistorySheet {
  const HistorySheet({
    required this.id,
    required this.moduleLabel,
    required this.groupLabel,
    required this.present,
    required this.absent,
    required this.registered,
    required this.isOpen,
    this.date,
  });

  final int id;
  final String moduleLabel;
  final String groupLabel;
  final int present;
  final int absent;
  final int registered;
  final bool isOpen;
  final DateTime? date;

  factory HistorySheet.fromJson(Map<String, dynamic> json) => HistorySheet(
        id: asInt(json['id']),
        moduleLabel: (json['module_label'] ?? '').toString(),
        groupLabel: (json['group_label'] ?? '').toString(),
        present: asInt(json['present']),
        absent: asInt(json['absent']),
        registered: asInt(json['registered']),
        isOpen: asBool(json['is_open']),
        date: asDate(json['session_date']),
      );
}

String _shortTime(dynamic value) {
  final raw = value?.toString() ?? '';
  return raw.length >= 5 ? raw.substring(0, 5) : raw;
}
