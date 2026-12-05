import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../models/professor_data.dart';
import '../../theme.dart';
import '../../widgets/common.dart';

class SessionQrScreen extends StatefulWidget {
  const SessionQrScreen({super.key, required this.session});

  final TeachingSession session;

  @override
  State<SessionQrScreen> createState() => _SessionQrScreenState();
}

class _SessionQrScreenState extends State<SessionQrScreen> {
  RollCallSheet? _sheet;
  Object? _error;
  Object? _refreshError;
  bool _loading = true;
  bool _toggling = false;
  int _secondsLeft = 0;
  Timer? _rotation;
  Timer? _countdown;

  @override
  void initState() {
    super.initState();
    _start();
  }

  @override
  void dispose() {
    _rotation?.cancel();
    _countdown?.cancel();
    super.dispose();
  }

  Future<void> _start() async {
    final state = AppScope.read(context);
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final sheet = await state.professor.startQr(widget.session.id);
      if (!mounted) {
        return;
      }
      _apply(sheet);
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

  void _apply(RollCallSheet sheet) {
    _rotation?.cancel();
    _countdown?.cancel();
    final refreshIn = sheet.expiresInSeconds > 0
        ? sheet.expiresInSeconds
        : sheet.rotationSeconds <= 0
            ? 10
            : sheet.rotationSeconds;
    setState(() {
      _sheet = sheet;
      _secondsLeft = refreshIn;
      _loading = false;
      _refreshError = null;
    });
    if (!sheet.isOpen) {
      return;
    }
    _rotation = Timer(Duration(seconds: refreshIn), _refresh);
    _countdown = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) {
        return;
      }
      setState(() {
        _secondsLeft = _secondsLeft > 0 ? _secondsLeft - 1 : 0;
      });
    });
  }

  Future<void> _refresh() async {
    final state = AppScope.read(context);
    try {
      final sheet = await state.professor.rollCall(widget.session.id);
      if (!mounted) {
        return;
      }
      _apply(sheet);
    } catch (error) {
      if (mounted) {
        setState(() => _refreshError = error);
        final retryIn = _sheet?.rotationSeconds ?? 10;
        _rotation?.cancel();
        _rotation = Timer(
          Duration(seconds: retryIn <= 0 ? 10 : retryIn),
          _refresh,
        );
      }
    }
  }

  Future<void> _toggle(RollCallStudent student) async {
    if (_toggling || !(_sheet?.isOpen ?? false)) {
      return;
    }
    final state = AppScope.read(context);
    final next = student.isPresent ? 'ABSENT' : 'PRESENT';
    setState(() => _toggling = true);
    try {
      final sheet = await state.professor.toggle(
        widget.session.id,
        studentId: student.studentId,
        status: next,
      );
      if (!mounted) {
        return;
      }
      setState(() => _sheet = sheet);
    } catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(describeError(context, error))),
      );
    } finally {
      if (mounted) {
        setState(() => _toggling = false);
      }
    }
  }

  Widget _counter(String label, int value, Color color) {
    return Expanded(
      child: Column(
        children: <Widget>[
          Text(
            '$value',
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w900,
              color: color,
            ),
          ),
          Text(label, style: const TextStyle(fontSize: 11)),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final sheet = _sheet;
    final session = widget.session;
    return Scaffold(
      appBar: AppBar(
        title: Text(
          tr(context, 'Attendance QR and group register',
              'QR الحضور وكشف الفوج'),
        ),
      ),
      body: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null && sheet == null) {
            return ErrorView(
                message: describeError(context, _error), onRetry: _start);
          }
          if (sheet == null) {
            return EmptyState(
              icon: Icons.qr_code_2,
              title: tr(
                context,
                'Unable to open the attendance register',
                'تعذر فتح كشف الغياب',
              ),
              message:
                  tr(context, 'Please try again.', 'أعد المحاولة من جديد.'),
            );
          }
          return RefreshIndicator(
            onRefresh: _refresh,
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
              children: <Widget>[
                SectionCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: <Widget>[
                      Text(
                        tr(context, 'Group taught', 'الفوج الذي يدرسه'),
                        style: TextStyle(
                          fontSize: 11,
                          color: Theme.of(context).colorScheme.onSurfaceVariant,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        <String>[
                          sheet.specialty,
                          sheet.section,
                          sheet.group.isEmpty
                              ? tr(context, 'Entire cohort', 'الدفعة كاملة')
                              : tr(
                                  context,
                                  'Group {value}',
                                  'فوج {value}',
                                  <String, Object?>{'value': sheet.group},
                                ),
                        ].where((part) => part.isNotEmpty).join(' • '),
                        style: const TextStyle(
                          fontWeight: FontWeight.w800,
                          fontSize: 14,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        '${session.when} — ${session.where}',
                        style: TextStyle(
                          fontSize: 11.5,
                          color: Theme.of(context).colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                SectionCard(
                  title: tr(context, 'Attendance QR code', 'رمز QR للحضور'),
                  trailing: StatusChip(
                    label: sheet.isOpen
                        ? tr(
                            context,
                            'Refreshes every {value} sec',
                            'يتجدد كل {value} ث',
                            <String, Object?>{
                              'value': sheet.rotationSeconds,
                            },
                          )
                        : tr(context, 'Closed', 'مغلقة'),
                    color: sheet.isOpen ? kEmerald : kDanger,
                  ),
                  child: Column(
                    children: <Widget>[
                      if (_refreshError != null) ...<Widget>[
                        Text(
                          tr(
                            context,
                            'Unable to refresh code: {error}',
                            'تعذر تحديث الرمز: {error}',
                            <String, Object?>{
                              'error': describeError(context, _refreshError),
                            },
                          ),
                          style: const TextStyle(
                            color: kDanger,
                            fontSize: 11,
                          ),
                        ),
                        const SizedBox(height: 8),
                      ],
                      Center(
                        child: Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(16),
                          ),
                          child: !sheet.isOpen
                              ? SizedBox(
                                  width: 210,
                                  height: 210,
                                  child: Center(
                                    child: Text(
                                      tr(
                                        context,
                                        'Attendance window has ended.',
                                        'انتهى كشف الحضور.',
                                      ),
                                    ),
                                  ),
                                )
                              : sheet.token.isEmpty
                                  ? SizedBox(
                                      width: 210,
                                      height: 210,
                                      child: Center(
                                        child: Text(
                                          tr(
                                            context,
                                            'Generating code…',
                                            'جارٍ توليد الرمز…',
                                          ),
                                        ),
                                      ),
                                    )
                                  : QrImageView(
                                      data: sheet.token,
                                      version: QrVersions.auto,
                                      size: 210,
                                      backgroundColor: Colors.white,
                                    ),
                        ),
                      ),
                      const SizedBox(height: 8),
                      if (sheet.isOpen)
                        Text(
                          tr(
                            context,
                            'Refreshes in {value} seconds',
                            'يتجدد خلال {value} ثانية',
                            <String, Object?>{'value': _secondsLeft},
                          ),
                          style: const TextStyle(
                            fontSize: 11.5,
                            color: kEmerald,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                SectionCard(
                  title: tr(
                    context,
                    'Attendance register — {value}',
                    'كشف الغياب — {value}',
                    <String, Object?>{'value': sheet.moduleLabel},
                  ),
                  trailing: _toggling
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : null,
                  child: Column(
                    children: <Widget>[
                      Row(
                        children: <Widget>[
                          _counter(tr(context, 'Present', 'حاضر'),
                              sheet.present, kEmerald),
                          _counter(tr(context, 'Absent', 'غائب'), sheet.absent,
                              kDanger),
                          _counter(tr(context, 'Pending', 'بالانتظار'),
                              sheet.pending, kCharcoal),
                        ],
                      ),
                      const Divider(height: 18),
                      for (final student in sheet.students)
                        _StudentRow(
                          student: student,
                          onToggle:
                              sheet.isOpen ? () => _toggle(student) : null,
                        ),
                      if (sheet.students.isEmpty)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                          child: Text(
                            tr(
                              context,
                              'No students in this group.',
                              'لا يوجد طلبة في هذه المجموعة.',
                            ),
                            textAlign: TextAlign.center,
                            style: const TextStyle(fontSize: 12),
                          ),
                        ),
                    ],
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  tr(
                    context,
                    'Students at risk of exclusion: {count} of {total}.',
                    'عدد الطلبة المهددين بالإقصاء: {count} من {total}.',
                    <String, Object?>{
                      'count': sheet.atRisk,
                      'total': sheet.total,
                    },
                  ),
                  style: TextStyle(
                    fontSize: 11.5,
                    color: sheet.atRisk > 0
                        ? kDanger
                        : Theme.of(context).colorScheme.onSurfaceVariant,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _StudentRow extends StatelessWidget {
  const _StudentRow({required this.student, required this.onToggle});

  final RollCallStudent student;
  final VoidCallback? onToggle;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final color = student.isPresent
        ? kEmerald
        : student.isAbsent
            ? kDanger
            : theme.colorScheme.onSurfaceVariant;
    return InkWell(
      borderRadius: BorderRadius.circular(12),
      onTap: onToggle,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 7),
        child: Row(
          children: <Widget>[
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    student.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontWeight: FontWeight.w600,
                      fontSize: 12.5,
                    ),
                  ),
                  Text(
                    student.matricule,
                    style: TextStyle(
                      fontSize: 10.5,
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                  if (student.atRisk) ...<Widget>[
                    const SizedBox(height: 3),
                    StatusChip(
                      label: student.exclusionLabel.isEmpty
                          ? tr(
                              context,
                              'At risk of exclusion: {value}/3 absences',
                              'مهدد بالإقصاء: {value}/3 غيابات',
                              <String, Object?>{
                                'value': student.unjustifiedCount,
                              },
                            )
                          : student.exclusionLabel,
                      color: kAmber,
                      icon: Icons.warning_amber_rounded,
                    ),
                  ],
                ],
              ),
            ),
            const SizedBox(width: 8),
            StatusChip(
              label: student.isPresent
                  ? tr(context, 'Present', 'حاضر')
                  : student.isAbsent
                      ? tr(context, 'Absent', 'غائب')
                      : '—',
              color: color,
              icon: student.isPresent
                  ? Icons.check
                  : student.isAbsent
                      ? Icons.close
                      : Icons.remove,
            ),
            IconButton(
              tooltip: tr(context, 'Toggle attendance', 'تبديل الحضور'),
              onPressed: onToggle,
              icon: Icon(
                student.isPresent ? Icons.toggle_on : Icons.toggle_off_outlined,
                color: student.isPresent ? kEmerald : kCharcoal,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
