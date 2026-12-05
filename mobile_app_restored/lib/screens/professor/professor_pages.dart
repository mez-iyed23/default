import 'package:material_ui/material_ui.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../models/professor_data.dart';
import '../../theme.dart';
import '../../utils/dates.dart';
import '../../widgets/common.dart';

// ---------------------------------------------------------------------------
// جدول التدريس
// ---------------------------------------------------------------------------
class TeachingScheduleScreen extends StatefulWidget {
  const TeachingScheduleScreen({super.key});

  @override
  State<TeachingScheduleScreen> createState() => _TeachingScheduleScreenState();
}

class _TeachingScheduleScreenState extends State<TeachingScheduleScreen> {
  ProfessorSchedule? _schedule;
  Object? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final state = AppScope.read(context);
    setState(() {
      _loading = _schedule == null;
      _error = null;
    });
    try {
      final schedule = await state.professor.schedule();
      if (!mounted) {
        return;
      }
      setState(() {
        _schedule = schedule;
        _loading = false;
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _error = error;
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final schedule = _schedule;
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'Timetable', 'جدول التدريس'))),
      body: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null && schedule == null) {
            return ErrorView(
                message: describeError(context, _error), onRetry: _load);
          }
          final sessions = schedule?.sessions ?? const <TeachingSession>[];
          if (sessions.isEmpty) {
            return EmptyState(
              icon: Icons.calendar_month_outlined,
              title: tr(context, 'No classes', 'لا توجد حصص'),
              message: tr(
                context,
                'Your classes will appear here after the timetable is published.',
                'ستظهر حصصك هنا بعد نشر الجدول.',
              ),
            );
          }
          return RefreshIndicator(
            onRefresh: _load,
            child: ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(16),
              itemCount: sessions.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, index) {
                final session = sessions[index];
                return SectionCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Row(
                        children: <Widget>[
                          Expanded(
                            child: Text(
                              '${session.moduleCode} — ${session.moduleName}',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontWeight: FontWeight.w800,
                                fontSize: 13,
                              ),
                            ),
                          ),
                          StatusChip(
                            label: session.typeLabel,
                            color: kEmerald,
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          const Icon(Icons.schedule, size: 15, color: kEmerald),
                          const SizedBox(width: 5),
                          Expanded(
                            child: Text(
                              tr(
                                context,
                                'When: {value}',
                                'متى: {value}',
                                <String, Object?>{'value': session.when},
                              ),
                              style: const TextStyle(fontSize: 12),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 2),
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          const Icon(Icons.place_outlined,
                              size: 15, color: kEmerald),
                          const SizedBox(width: 5),
                          Expanded(
                            child: Text(
                              tr(
                                context,
                                'Where: {value}',
                                'أين: {value}',
                                <String, Object?>{'value': session.where},
                              ),
                              style: const TextStyle(fontSize: 12),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 2),
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          const Icon(Icons.groups_outlined,
                              size: 15, color: kEmerald),
                          const SizedBox(width: 5),
                          Expanded(
                            child: Text(
                              tr(
                                context,
                                'Who: {value}',
                                'من: {value}',
                                <String, Object?>{
                                  'value': <String>[
                                    session.specialty,
                                    session.section,
                                    localizedGroupLabel(
                                      context,
                                      session.group.isEmpty
                                          ? 'الدفعة كاملة'
                                          : 'فوج ${session.group}',
                                    ),
                                    session.typeLabel,
                                  ].join(' — '),
                                },
                              ),
                              style: const TextStyle(
                                fontSize: 12,
                                height: 1.3,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                );
              },
            ),
          );
        },
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Feature #1 — إعلان عاجل للفوج
// ---------------------------------------------------------------------------
class QuickAnnouncementScreen extends StatefulWidget {
  const QuickAnnouncementScreen({super.key});

  @override
  State<QuickAnnouncementScreen> createState() =>
      _QuickAnnouncementScreenState();
}

class _QuickAnnouncementScreenState extends State<QuickAnnouncementScreen> {
  final GlobalKey<FormState> _form = GlobalKey<FormState>();
  final TextEditingController _specialty = TextEditingController();
  final TextEditingController _section = TextEditingController();
  final TextEditingController _group = TextEditingController();
  final TextEditingController _title = TextEditingController();
  final TextEditingController _message = TextEditingController();
  bool _loading = true;
  bool _submitting = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    _prefill();
  }

  @override
  void dispose() {
    _specialty.dispose();
    _section.dispose();
    _group.dispose();
    _title.dispose();
    _message.dispose();
    super.dispose();
  }

  Future<void> _prefill() async {
    final state = AppScope.read(context);
    try {
      final schedule = await state.professor.schedule();
      if (!mounted) {
        return;
      }
      final modules = schedule.profile['assigned_modules'];
      if (modules is List && modules.isNotEmpty) {
        final first = modules.first;
        if (first is Map) {
          _specialty.text =
              (first['specialty_code'] ?? _specialty.text).toString();
          _section.text = (first['section'] ?? _section.text).toString();
        }
      }
      final session = state.session;
      _specialty.text = _specialty.text.isEmpty
          ? session?.specialtyCode ?? ''
          : _specialty.text;
      _section.text =
          _section.text.isEmpty ? session?.section ?? '' : _section.text;
      setState(() {
        _loading = false;
        _error = null;
      });
    } catch (error) {
      if (mounted) {
        final session = state.session;
        _specialty.text = session?.specialtyCode ?? '';
        _section.text = session?.section ?? '';
        setState(() {
          _loading = false;
          _error = describeError(context, error);
        });
      }
    }
  }

  Future<void> _submit() async {
    if (!(_form.currentState?.validate() ?? false)) {
      return;
    }
    final state = AppScope.read(context);
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final result = await state.professor.announce(
        specialtyCode: _specialty.text,
        section: _section.text,
        group: _group.text,
        title: _title.text.trim().isEmpty
            ? tr(context, 'Urgent group announcement', 'إعلان عاجل للفوج')
            : _title.text,
        message: _message.text,
      );
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            tr(
              context,
              'Announcement sent to {value} students.',
              'تم إرسال الإعلان إلى {value} طالب.',
              <String, Object?>{'value': result['sent'] ?? 0},
            ),
          ),
        ),
      );
      Navigator.of(context).pop();
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = describeError(context, error));
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title:
            Text(tr(context, 'Urgent group announcement', 'إعلان عاجل للفوج')),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    Text(
                      tr(
                        context,
                        'An instant notification is sent to students in the selected specialty, section, and group.',
                        'يُرسل إشعار فوري لطلبة الشعبة والقسم والفوج المحدد.',
                      ),
                      style: const TextStyle(fontSize: 12),
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _specialty,
                      decoration: InputDecoration(
                        labelText: tr(context, 'Specialty code', 'رمز الشعبة'),
                        hintText: 'GL',
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? tr(context, 'Enter the specialty code.',
                                  'أدخل رمز الشعبة.')
                              : null,
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _section,
                      decoration: InputDecoration(
                        labelText: tr(context, 'Section', 'القسم'),
                        hintText: 'GL-3',
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? tr(context, 'Enter the section.', 'أدخل القسم.')
                              : null,
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _group,
                      decoration: InputDecoration(
                        labelText: tr(context, 'Group', 'الفوج'),
                        hintText: tr(
                          context,
                          'Group 1 (leave blank for the whole cohort)',
                          'Groupe 1 (فارغ = الدفعة كاملة)',
                        ),
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _title,
                      decoration: InputDecoration(
                        labelText:
                            tr(context, 'Announcement title', 'عنوان الإعلان'),
                        hintText:
                            tr(context, 'Urgent announcement', 'إعلان عاجل'),
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _message,
                      maxLines: 4,
                      decoration: InputDecoration(
                        labelText:
                            tr(context, 'Announcement text', 'نص الإعلان'),
                        hintText: tr(
                          context,
                          'Bring your laptop to the TP class…',
                          'أحضروا الحاسوب المحمول لحصة TP…',
                        ),
                        alignLabelWithHint: true,
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? tr(context, 'Enter the announcement text.',
                                  'أدخل نص الإعلان.')
                              : null,
                    ),
                    if (_error != null) ...<Widget>[
                      const SizedBox(height: 10),
                      Text(
                        describeError(context, _error),
                        style: const TextStyle(color: kDanger, fontSize: 12),
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _submitting ? null : _submit,
                      child: Text(
                        _submitting
                            ? tr(context, 'Sending…', 'جارٍ الإرسال…')
                            : tr(context, 'Send announcement', 'إرسال الإعلان'),
                      ),
                    ),
                  ],
                ),
              ),
            ),
    );
  }
}

// ---------------------------------------------------------------------------
// Feature #2 — طلب تعويض / تغيير قاعة
// ---------------------------------------------------------------------------
class MakeupRequestScreen extends StatefulWidget {
  const MakeupRequestScreen({super.key});

  @override
  State<MakeupRequestScreen> createState() => _MakeupRequestScreenState();
}

class _MakeupRequestScreenState extends State<MakeupRequestScreen> {
  final GlobalKey<FormState> _form = GlobalKey<FormState>();
  final TextEditingController _start = TextEditingController(text: '10:00');
  final TextEditingController _end = TextEditingController(text: '11:30');
  final TextEditingController _room = TextEditingController();
  final TextEditingController _reason = TextEditingController();

  List<TeachingSession> _sessions = const <TeachingSession>[];
  String _kind = 'makeup';
  int? _sessionId;
  DateTime _date = DateTime.now().add(const Duration(days: 2));
  bool _loading = true;
  bool _submitting = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    _loadSessions();
  }

  @override
  void dispose() {
    _start.dispose();
    _end.dispose();
    _room.dispose();
    _reason.dispose();
    super.dispose();
  }

  Future<void> _loadSessions() async {
    final state = AppScope.read(context);
    try {
      final schedule = await state.professor.schedule();
      if (!mounted) {
        return;
      }
      setState(() {
        _sessions = schedule.sessions;
        final eligible = _eligibleSessions;
        _sessionId = eligible.isEmpty ? null : eligible.first.id;
        _room.text = eligible.isEmpty ? '' : eligible.first.roomCode;
        _loading = false;
        _error = null;
      });
    } catch (error) {
      if (mounted) {
        setState(() {
          _loading = false;
          _error = describeError(context, error);
        });
      }
    }
  }

  List<TeachingSession> get _eligibleSessions => _sessions
      .where(
        (session) => _kind == 'makeup'
            ? session.status == 'CANCELLED'
            : session.status == 'PUBLISHED' &&
                session.date != null &&
                !session.date!.isBefore(DateTime(
                  DateTime.now().year,
                  DateTime.now().month,
                  DateTime.now().day,
                )),
      )
      .toList();

  void _selectSession(int? id) {
    _sessionId = id;
    for (final session in _sessions) {
      if (session.id != id) {
        continue;
      }
      _room.text = session.roomCode;
      if (_kind == 'room_change') {
        final sessionDate = session.date;
        if (sessionDate != null) {
          final today = DateTime.now();
          final sessionDay =
              DateTime(sessionDate.year, sessionDate.month, sessionDate.day);
          final todayDay = DateTime(today.year, today.month, today.day);
          _date = sessionDay.isBefore(todayDay) ? todayDay : sessionDay;
        }
        _start.text = session.startTime;
        _end.text = session.endTime;
      }
      break;
    }
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime.now(),
      lastDate: DateTime.now().add(const Duration(days: 180)),
    );
    if (picked != null && mounted) {
      setState(() => _date = picked);
    }
  }

  Future<void> _submit() async {
    if (_sessionId == null) {
      setState(() {
        _error = _kind == 'makeup'
            ? tr(
                context,
                'No cancelled class is available for a make-up request.',
                'لا توجد حصة ملغاة متاحة لطلب التعويض.',
              )
            : tr(
                context,
                'No published class is available for a room change.',
                'لا توجد حصة منشورة لتغيير قاعتها.',
              );
      });
      return;
    }
    if (_kind == 'room_change') {
      for (final session in _sessions) {
        final originalDate = session.date;
        if (session.id != _sessionId || originalDate == null) {
          continue;
        }
        final sameDate = originalDate.year == _date.year &&
            originalDate.month == _date.month &&
            originalDate.day == _date.day;
        final sameRoom =
            _room.text.trim().toUpperCase() == session.roomCode.toUpperCase();
        if (sameDate &&
            sameRoom &&
            _start.text.trim() == session.startTime &&
            _end.text.trim() == session.endTime) {
          setState(() {
            _error = tr(
              context,
              'Change the room, date, or time before sending the request.',
              'غيّر القاعة أو التاريخ أو الوقت قبل إرسال الطلب.',
            );
          });
          return;
        }
      }
    }
    if (!(_form.currentState?.validate() ?? false)) {
      return;
    }
    final state = AppScope.read(context);
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final result = await state.professor.requestScheduleChange(
        kind: _kind,
        sessionId: _sessionId,
        preferredDate: _date,
        startTime: _start.text,
        endTime: _end.text,
        room: _room.text,
        reason: _reason.text,
      );
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            (result['message'] ??
                    tr(
                      context,
                      'Request sent to the department head.',
                      'تم إرسال الطلب إلى رئيس القسم.',
                    ))
                .toString(),
          ),
        ),
      );
      Navigator.of(context).pop();
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = describeError(context, error));
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(
          tr(context, 'Make-up class / room change', 'طلب تعويض / تغيير قاعة'),
        ),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    Text(
                      tr(
                        context,
                        'Make-up or room-change requests are reviewed before the timetable is updated.',
                        'يُراجع طلب التعويض أو تغيير القاعة قبل تحديث الجدول.',
                      ),
                      style: const TextStyle(fontSize: 12),
                    ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      initialValue: _kind,
                      items: <DropdownMenuItem<String>>[
                        DropdownMenuItem(
                          value: 'makeup',
                          child: Text(
                            tr(
                              context,
                              'Make-up class (Rattrapage)',
                              'حصة تعويضية (Rattrapage)',
                            ),
                          ),
                        ),
                        DropdownMenuItem(
                          value: 'room_change',
                          child: Text(
                            tr(
                              context,
                              'Room change (Changement de salle)',
                              'تغيير قاعة (Changement de salle)',
                            ),
                          ),
                        ),
                      ],
                      onChanged: (value) => setState(() {
                        _kind = value ?? 'makeup';
                        final eligible = _eligibleSessions;
                        _selectSession(
                          eligible.isEmpty ? null : eligible.first.id,
                        );
                      }),
                      decoration: InputDecoration(
                        labelText: tr(context, 'Request type', 'نوع الطلب'),
                      ),
                    ),
                    const SizedBox(height: 10),
                    if (_eligibleSessions.isNotEmpty)
                      DropdownButtonFormField<int>(
                        initialValue: _sessionId,
                        isExpanded: true,
                        items: <DropdownMenuItem<int>>[
                          for (final session in _eligibleSessions)
                            DropdownMenuItem<int>(
                              value: session.id,
                              child: Text(
                                '${session.moduleCode} — ${session.when}',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                        ],
                        onChanged: (value) =>
                            setState(() => _selectSession(value)),
                        decoration: InputDecoration(
                          labelText:
                              tr(context, 'Related class', 'الحصة المعنية'),
                        ),
                      )
                    else
                      Text(
                        _kind == 'makeup'
                            ? tr(
                                context,
                                'No cancelled class is available for a make-up request.',
                                'لا توجد حصص ملغاة متاحة لطلب التعويض.',
                              )
                            : tr(
                                context,
                                'No published class is available for a room change.',
                                'لا توجد حصص منشورة لتغيير قاعتها.',
                              ),
                        style: const TextStyle(color: kDanger, fontSize: 12),
                      ),
                    const SizedBox(height: 10),
                    OutlinedButton.icon(
                      onPressed: _pickDate,
                      icon: const Icon(Icons.event_outlined),
                      label: Text(
                        tr(
                          context,
                          'Proposed date: {value}',
                          'التاريخ المقترح: {value}',
                          <String, Object?>{'value': shortDay(_date)},
                        ),
                      ),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: <Widget>[
                        Expanded(
                          child: TextFormField(
                            controller: _start,
                            decoration: InputDecoration(
                              labelText:
                                  tr(context, 'From (HH:MM)', 'من (HH:MM)'),
                            ),
                            validator: (value) => _isTime(value)
                                ? null
                                : tr(context, 'Enter a valid time.',
                                    'أدخل وقتاً صالحاً.'),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: TextFormField(
                            controller: _end,
                            decoration: InputDecoration(
                              labelText:
                                  tr(context, 'To (HH:MM)', 'إلى (HH:MM)'),
                            ),
                            validator: (value) =>
                                _isTimeAfter(value, _start.text)
                                    ? null
                                    : tr(
                                        context,
                                        'Must be after the start time.',
                                        'يجب أن يكون بعد وقت البداية.'),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _room,
                      decoration: InputDecoration(
                        labelText: tr(context, 'Room', 'القاعة'),
                        hintText: 'AMPHI-B',
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? tr(context, 'Enter the room.', 'أدخل القاعة.')
                              : null,
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _reason,
                      maxLines: 3,
                      decoration: InputDecoration(
                        labelText: tr(context, 'Reason', 'السبب'),
                        alignLabelWithHint: true,
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? tr(
                                  context,
                                  'Enter the reason for the request.',
                                  'أدخل سبب الطلب.',
                                )
                              : null,
                    ),
                    if (_error != null) ...<Widget>[
                      const SizedBox(height: 10),
                      Text(
                        describeError(context, _error),
                        style: const TextStyle(color: kDanger, fontSize: 12),
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed:
                          _submitting || _sessionId == null ? null : _submit,
                      child: Text(
                        _submitting
                            ? tr(context, 'Sending…', 'جارٍ الإرسال…')
                            : tr(context, 'Send request', 'إرسال الطلب'),
                      ),
                    ),
                  ],
                ),
              ),
            ),
    );
  }
}

bool _isTime(String? value) {
  final raw = (value ?? '').trim();
  final match = RegExp(r'^([01]?\d|2[0-3]):[0-5]\d$').hasMatch(raw);
  return match;
}

bool _isTimeAfter(String? value, String start) {
  if (!_isTime(value) || !_isTime(start)) {
    return false;
  }
  int minutes(String raw) {
    final parts = raw.split(':');
    return int.parse(parts[0]) * 60 + int.parse(parts[1]);
  }

  return minutes(value!.trim()) > minutes(start.trim());
}

// ---------------------------------------------------------------------------
// Feature #3 — إبلاغ مسبق عن غياب
// ---------------------------------------------------------------------------
class AbsenceDeclarationScreen extends StatefulWidget {
  const AbsenceDeclarationScreen({super.key});

  @override
  State<AbsenceDeclarationScreen> createState() =>
      _AbsenceDeclarationScreenState();
}

class _AbsenceDeclarationScreenState extends State<AbsenceDeclarationScreen> {
  final GlobalKey<FormState> _form = GlobalKey<FormState>();
  final TextEditingController _reason = TextEditingController();
  List<TeachingSession> _allSessions = const <TeachingSession>[];
  List<TeachingSession> _sessions = const <TeachingSession>[];
  int? _sessionId;
  DateTime _date = DateTime.now();
  bool _loading = true;
  bool _submitting = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    _loadSessions();
  }

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  Future<void> _loadSessions() async {
    final state = AppScope.read(context);
    try {
      final schedule = await state.professor.schedule();
      if (!mounted) {
        return;
      }
      setState(() {
        _allSessions = schedule.sessions
            .where((session) => session.status == 'PUBLISHED')
            .toList();
        _updateSessionsForDate();
        _loading = false;
        _error = null;
      });
    } catch (error) {
      if (mounted) {
        setState(() {
          _loading = false;
          _error = describeError(context, error);
        });
      }
    }
  }

  void _updateSessionsForDate() {
    _sessions = _allSessions.where((session) {
      final date = session.date;
      return date != null &&
          date.year == _date.year &&
          date.month == _date.month &&
          date.day == _date.day;
    }).toList();
    if (!_sessions.any((session) => session.id == _sessionId)) {
      _sessionId = _sessions.isEmpty ? null : _sessions.first.id;
    }
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime.now().subtract(const Duration(days: 1)),
      lastDate: DateTime.now().add(const Duration(days: 180)),
    );
    if (picked != null && mounted) {
      setState(() {
        _date = picked;
        _updateSessionsForDate();
      });
    }
  }

  Future<void> _submit() async {
    if (!(_form.currentState?.validate() ?? false)) {
      return;
    }
    final state = AppScope.read(context);
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final result = await state.professor.declareAbsence(
        date: _date,
        reason: _reason.text,
        sessionId: _sessionId,
      );
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            tr(
              context,
              'Absence report sent: {admins} administrators and {students} students.',
              'تم الإبلاغ: {admins} إدارة و{students} طالب.',
              <String, Object?>{
                'admins': result['notified_admins'] ?? 0,
                'students': result['notified_students'] ?? 0,
              },
            ),
          ),
        ),
      );
      Navigator.of(context).pop();
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = describeError(context, error));
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar:
          AppBar(title: Text(tr(context, 'Absence report', 'إبلاغ عن غياب'))),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    Text(
                      tr(
                        context,
                        'When a published class is selected, its students and the administration are notified.',
                        'عند اختيار حصة منشورة، يصل الإشعار إلى طلبتها وإلى الإدارة.',
                      ),
                      style: const TextStyle(fontSize: 12),
                    ),
                    const SizedBox(height: 12),
                    OutlinedButton.icon(
                      onPressed: _pickDate,
                      icon: const Icon(Icons.event_outlined),
                      label: Text(
                        tr(
                          context,
                          'Absence date: {value}',
                          'تاريخ الغياب: {value}',
                          <String, Object?>{'value': shortDay(_date)},
                        ),
                      ),
                    ),
                    const SizedBox(height: 10),
                    if (_sessions.isNotEmpty)
                      DropdownButtonFormField<int>(
                        initialValue: _sessionId,
                        isExpanded: true,
                        items: <DropdownMenuItem<int>>[
                          for (final session in _sessions)
                            DropdownMenuItem<int>(
                              value: session.id,
                              child: Text(
                                '${session.moduleCode} — ${session.when}',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                        ],
                        onChanged: (value) =>
                            setState(() => _sessionId = value),
                        decoration: InputDecoration(
                          labelText:
                              tr(context, 'Related class', 'الحصة المعنية'),
                        ),
                      )
                    else
                      Text(
                        tr(
                          context,
                          'No published class on this date; only the department will be notified.',
                          'لا توجد حصة منشورة في هذا التاريخ؛ سيُبلَّغ القسم فقط.',
                        ),
                        style: const TextStyle(fontSize: 12),
                      ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _reason,
                      maxLines: 4,
                      decoration: InputDecoration(
                        labelText: tr(context, 'Absence reason', 'سبب الغياب'),
                        alignLabelWithHint: true,
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? tr(
                                  context,
                                  'Enter the reason for the absence.',
                                  'أدخل سبب الغياب.',
                                )
                              : null,
                    ),
                    if (_error != null) ...<Widget>[
                      const SizedBox(height: 10),
                      Text(
                        describeError(context, _error),
                        style: const TextStyle(color: kDanger, fontSize: 12),
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _submitting ? null : _submit,
                      child: Text(
                        _submitting
                            ? tr(context, 'Sending…', 'جارٍ الإبلاغ…')
                            : tr(
                                context,
                                'Notify administration and students',
                                'إبلاغ الإدارة والطلبة',
                              ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
    );
  }
}

// ---------------------------------------------------------------------------
// قوائم الغيابات (historique)
// ---------------------------------------------------------------------------
class AttendanceHistoryScreen extends StatefulWidget {
  const AttendanceHistoryScreen({super.key});

  @override
  State<AttendanceHistoryScreen> createState() =>
      _AttendanceHistoryScreenState();
}

class _AttendanceHistoryScreenState extends State<AttendanceHistoryScreen> {
  List<HistorySheet>? _sheets;
  Object? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final state = AppScope.read(context);
    setState(() {
      _loading = _sheets == null;
      _error = null;
    });
    try {
      final sheets = await state.professor.history();
      if (!mounted) {
        return;
      }
      setState(() {
        _sheets = sheets;
        _loading = false;
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _error = error;
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final sheets = _sheets;
    return Scaffold(
      appBar:
          AppBar(title: Text(tr(context, 'Absence lists', 'قوائم الغيابات'))),
      body: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null && sheets == null) {
            return ErrorView(
                message: describeError(context, _error), onRetry: _load);
          }
          final rows = sheets ?? const <HistorySheet>[];
          if (rows.isEmpty) {
            return EmptyState(
              icon: Icons.fact_check_outlined,
              title: tr(context, 'No registers', 'لا توجد قوائم'),
              message: tr(
                context,
                'Attendance registers you opened will appear here.',
                'ستظهر هنا كشوف الغياب التي فتحتها.',
              ),
            );
          }
          return RefreshIndicator(
            onRefresh: _load,
            child: ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(16),
              itemCount: rows.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, index) {
                final sheet = rows[index];
                return SectionCard(
                  child: Row(
                    children: <Widget>[
                      Container(
                        width: 44,
                        height: 44,
                        decoration: BoxDecoration(
                          color: kEmerald.withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: const Icon(Icons.fact_check_outlined,
                            color: kEmerald, size: 22),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: <Widget>[
                            Text(
                              sheet.moduleLabel,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                                fontSize: 13,
                              ),
                            ),
                            const SizedBox(height: 3),
                            Text(
                              '${shortDay(sheet.date)} • '
                              '${localizedGroupLabel(context, sheet.groupLabel)}',
                              style: TextStyle(
                                fontSize: 11,
                                color: Theme.of(context)
                                    .colorScheme
                                    .onSurfaceVariant,
                              ),
                            ),
                          ],
                        ),
                      ),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: <Widget>[
                          StatusChip(
                            label: tr(
                              context,
                              'Present {value}',
                              'حاضر {value}',
                              <String, Object?>{'value': sheet.present},
                            ),
                            color: kEmerald,
                          ),
                          const SizedBox(height: 4),
                          StatusChip(
                            label: tr(
                              context,
                              'Absent {value}',
                              'غائب {value}',
                              <String, Object?>{'value': sheet.absent},
                            ),
                            color: sheet.absent > 0 ? kDanger : kCharcoal,
                          ),
                        ],
                      ),
                    ],
                  ),
                );
              },
            ),
          );
        },
      ),
    );
  }
}
