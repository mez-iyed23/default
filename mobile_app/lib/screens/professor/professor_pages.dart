import 'package:flutter/material.dart';

import '../../core/app_scope.dart';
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
  State<TeachingScheduleScreen> createState() =>
      _TeachingScheduleScreenState();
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
      appBar: AppBar(title: const Text('جدول التدريس')),
      body: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null && schedule == null) {
            return ErrorView(message: describeError(_error), onRetry: _load);
          }
          final sessions = schedule?.sessions ?? const <TeachingSession>[];
          if (sessions.isEmpty) {
            return const EmptyState(
              icon: Icons.calendar_month_outlined,
              title: 'لا توجد حصص',
              message: 'ستظهر حصصك هنا بعد نشر الجدول.',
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
                              'متى: ${session.when}',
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
                              'أين: ${session.where}',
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
                              'من: ${session.who}',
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
    final session = state.session;
    _specialty.text = session?.specialtyCode ?? '';
    _section.text = session?.section ?? '';
    setState(() => _loading = false);
    try {
      final schedule = await state.professor.schedule();
      if (!mounted) {
        return;
      }
      final modules = schedule.profile['assigned_modules'];
      if (modules is List && modules.isNotEmpty) {
        final first = modules.first;
        if (first is Map) {
          _specialty.text = (first['specialty_code'] ?? _specialty.text)
              .toString();
          _section.text =
              (first['section'] ?? _section.text).toString();
        }
      }
    } catch (_) {
      // Pré-remplissage facultatif : le formulaire reste utilisable.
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
            ? 'إعلان عاجل للفوج'
            : _title.text,
        message: _message.text,
      );
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'تم إرسال الإعلان إلى ${result['sent'] ?? 0} طالب.',
          ),
        ),
      );
      Navigator.of(context).pop();
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = describeError(error));
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('إعلان عاجل للفوج')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    const Text(
                      'يُرسل إشعار فوري لطلبة الشعبة والقسم والفوج المحدد.',
                      style: TextStyle(fontSize: 12),
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _specialty,
                      decoration: const InputDecoration(
                        labelText: 'رمز الشعبة',
                        hintText: 'GL',
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? 'أدخل رمز الشعبة.'
                              : null,
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _section,
                      decoration: const InputDecoration(
                        labelText: 'القسم',
                        hintText: 'GL-3',
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? 'أدخل القسم.'
                              : null,
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _group,
                      decoration: const InputDecoration(
                        labelText: 'الفوج',
                        hintText: 'Groupe 1 (فارغ = الدفعة كاملة)',
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _title,
                      decoration: const InputDecoration(
                        labelText: 'عنوان الإعلان',
                        hintText: 'إعلان عاجل',
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _message,
                      maxLines: 4,
                      decoration: const InputDecoration(
                        labelText: 'نص الإعلان',
                        hintText: 'أحضروا الحاسوب المحمول لحصة TP…',
                        alignLabelWithHint: true,
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? 'أدخل نص الإعلان.'
                              : null,
                    ),
                    if (_error != null) ...<Widget>[
                      const SizedBox(height: 10),
                      Text(
                        _error!,
                        style: const TextStyle(color: kDanger, fontSize: 12),
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _submitting ? null : _submit,
                      child: Text(
                        _submitting ? 'جارٍ الإرسال…' : 'إرسال الإعلان',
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
        _sessionId = _sessions.isEmpty ? null : _sessions.first.id;
        _room.text = _sessions.isEmpty ? '' : _sessions.first.roomCode;
        _loading = false;
      });
    } catch (_) {
      if (mounted) {
        setState(() => _loading = false);
      }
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
            (result['message'] ?? 'تم إرسال الطلب إلى رئيس القسم.').toString(),
          ),
        ),
      );
      Navigator.of(context).pop();
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = describeError(error));
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('طلب تعويض / تغيير قاعة')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    const Text(
                      'يُرسل الطلب إلى رئيس القسم (N1) ويُحدَّث الجدول بعد الموافقة.',
                      style: TextStyle(fontSize: 12),
                    ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      value: _kind,
                      items: const <DropdownMenuItem<String>>[
                        DropdownMenuItem(
                          value: 'makeup',
                          child: Text('حصة تعويضية (Rattrapage)'),
                        ),
                        DropdownMenuItem(
                          value: 'room_change',
                          child: Text('تغيير قاعة (Changement de salle)'),
                        ),
                      ],
                      onChanged: (value) =>
                          setState(() => _kind = value ?? 'makeup'),
                      decoration: const InputDecoration(labelText: 'نوع الطلب'),
                    ),
                    const SizedBox(height: 10),
                    if (_sessions.isNotEmpty)
                      DropdownButtonFormField<int>(
                        value: _sessionId,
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
                        onChanged: (value) => setState(() {
                          _sessionId = value;
                          for (final session in _sessions) {
                            if (session.id == value) {
                              _room.text = session.roomCode;
                            }
                          }
                        }),
                        decoration:
                            const InputDecoration(labelText: 'الحصة المعنية'),
                      ),
                    const SizedBox(height: 10),
                    OutlinedButton.icon(
                      onPressed: _pickDate,
                      icon: const Icon(Icons.event_outlined),
                      label: Text('التاريخ المقترح: ${shortDay(_date)}'),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: <Widget>[
                        Expanded(
                          child: TextFormField(
                            controller: _start,
                            decoration: const InputDecoration(
                              labelText: 'من (HH:MM)',
                            ),
                            validator: (value) => _isTime(value)
                                ? null
                                : 'أدخل وقتاً صالحاً.',
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: TextFormField(
                            controller: _end,
                            decoration: const InputDecoration(
                              labelText: 'إلى (HH:MM)',
                            ),
                            validator: (value) => _isTime(value)
                                ? null
                                : 'أدخل وقتاً صالحاً.',
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _room,
                      decoration: const InputDecoration(
                        labelText: 'القاعة',
                        hintText: 'AMPHI-B',
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? 'أدخل القاعة.'
                              : null,
                    ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _reason,
                      maxLines: 3,
                      decoration: const InputDecoration(
                        labelText: 'السبب',
                        alignLabelWithHint: true,
                      ),
                    ),
                    if (_error != null) ...<Widget>[
                      const SizedBox(height: 10),
                      Text(
                        _error!,
                        style: const TextStyle(color: kDanger, fontSize: 12),
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _submitting ? null : _submit,
                      child: Text(
                        _submitting ? 'جارٍ الإرسال…' : 'إرسال الطلب',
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
      final today =
          schedule.sessions.where((session) => session.isToday).toList();
      setState(() {
        _sessions = today.isEmpty ? schedule.sessions : today;
        _sessionId = _sessions.isEmpty ? null : _sessions.first.id;
        _date = _sessions.isEmpty
            ? _date
            : (_sessions.first.date ?? _date);
        _loading = false;
      });
    } catch (_) {
      if (mounted) {
        setState(() => _loading = false);
      }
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
      setState(() => _date = picked);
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
            'تم الإبلاغ: ${result['notified_admins'] ?? 0} إدارة و'
            '${result['notified_students'] ?? 0} طالب.',
          ),
        ),
      );
      Navigator.of(context).pop();
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = describeError(error));
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('إبلاغ عن غياب')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    const Text(
                      'يُبلَّغ رئيس القسم والطلبة المعنيون مسبقاً بالغياب.',
                      style: TextStyle(fontSize: 12),
                    ),
                    const SizedBox(height: 12),
                    OutlinedButton.icon(
                      onPressed: _pickDate,
                      icon: const Icon(Icons.event_outlined),
                      label: Text('تاريخ الغياب: ${shortDay(_date)}'),
                    ),
                    const SizedBox(height: 10),
                    if (_sessions.isNotEmpty)
                      DropdownButtonFormField<int>(
                        value: _sessionId,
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
                        decoration:
                            const InputDecoration(labelText: 'الحصة المعنية'),
                      ),
                    const SizedBox(height: 10),
                    TextFormField(
                      controller: _reason,
                      maxLines: 4,
                      decoration: const InputDecoration(
                        labelText: 'سبب الغياب',
                        alignLabelWithHint: true,
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? 'أدخل سبب الغياب.'
                              : null,
                    ),
                    if (_error != null) ...<Widget>[
                      const SizedBox(height: 10),
                      Text(
                        _error!,
                        style: const TextStyle(color: kDanger, fontSize: 12),
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _submitting ? null : _submit,
                      child: Text(
                        _submitting ? 'جارٍ الإبلاغ…' : 'إبلاغ الإدارة والطلبة',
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
      appBar: AppBar(title: const Text('قوائم الغيابات')),
      body: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null && sheets == null) {
            return ErrorView(message: describeError(_error), onRetry: _load);
          }
          final rows = sheets ?? const <HistorySheet>[];
          if (rows.isEmpty) {
            return const EmptyState(
              icon: Icons.fact_check_outlined,
              title: 'لا توجد قوائم',
              message: 'ستظهر هنا كشوف الغياب التي فتحتها.',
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
                          color: kEmerald.withOpacity(0.12),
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
                              '${shortDay(sheet.date)} • ${sheet.groupLabel}',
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
                            label: 'حاضر ${sheet.present}',
                            color: kEmerald,
                          ),
                          const SizedBox(height: 4),
                          StatusChip(
                            label: 'غائب ${sheet.absent}',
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
