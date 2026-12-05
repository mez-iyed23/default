import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../models/professor_data.dart';
import '../../theme.dart';
import '../../utils/dates.dart';
import '../../widgets/common.dart';
import 'professor_pages.dart';
import 'session_qr_screen.dart';

class ProfessorHomeScreen extends StatefulWidget {
  const ProfessorHomeScreen({super.key});

  @override
  State<ProfessorHomeScreen> createState() => _ProfessorHomeScreenState();
}

class _ProfessorHomeScreenState extends State<ProfessorHomeScreen> {
  ProfessorSchedule? _schedule;
  Object? _error;
  bool _loading = true;
  int _tick = 0;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) {
        setState(() => _tick++);
      }
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    final state = AppScope.read(context);
    if (mounted) {
      setState(() {
        _loading = _schedule == null;
        _error = null;
      });
    }
    try {
      final schedule = await state.professor.schedule();
      if (!mounted) {
        return;
      }
      setState(() {
        _schedule = schedule;
        _loading = false;
      });
      await state.refreshUnread();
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

  void _open(Widget screen, {bool refreshOnReturn = false}) {
    Navigator.of(context)
        .push(MaterialPageRoute<void>(builder: (_) => screen))
        .then((_) {
      if (refreshOnReturn && mounted) {
        _load();
      }
    });
  }

  TeachingSession? _current() {
    final sessions = _schedule?.sessions ?? const <TeachingSession>[];
    final published =
        sessions.where((session) => session.status == 'PUBLISHED').toList();
    final now = DateTime.now();
    final activeToday = published.where((session) {
      final start = _sessionTime(session, session.startTime);
      final end = _sessionTime(session, session.endTime);
      return start != null &&
          end != null &&
          !start.isAfter(now) &&
          end.isAfter(now);
    }).toList();
    if (activeToday.isNotEmpty) {
      return activeToday.first;
    }
    final upcoming = published.where((session) {
      final start = _sessionTime(session, session.startTime);
      return start != null && start.isAfter(now);
    }).toList();
    return upcoming.isEmpty ? null : upcoming.first;
  }

  DateTime? _sessionTime(TeachingSession session, String time) {
    final date = session.date;
    final parts = time.split(':');
    if (date == null ||
        parts.length != 2 ||
        int.tryParse(parts[0]) == null ||
        int.tryParse(parts[1]) == null) {
      return null;
    }
    return DateTime(
      date.year,
      date.month,
      date.day,
      int.parse(parts[0]),
      int.parse(parts[1]),
    );
  }

  DeadlineAlert? _deadlineFor(int sessionId) {
    final deadlines = _schedule?.deadlines ?? const <DeadlineAlert>[];
    for (final alert in deadlines) {
      if (alert.sessionId == sessionId) {
        return alert;
      }
    }
    return null;
  }

  Widget _sessionCard(TeachingSession session) {
    final alert = _deadlineFor(session.id);
    final remaining = alert == null
        ? 0
        : alert.isOverdue
            ? 0
            : (alert.graceRemainingSeconds - _tick).clamp(0, 3600).toInt();
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        gradient: kStudentCardGradient,
        borderRadius: BorderRadius.circular(22),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              const Icon(Icons.schedule, color: Colors.white, size: 18),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  session.isToday
                      ? tr(
                          context,
                          'Current / next class — when',
                          'الحصة الحالية / القادمة — متى',
                        )
                      : tr(context, 'Next class — when', 'الحصة القادمة — متى'),
                  style: TextStyle(
                    color: Colors.white.withValues(alpha: 0.9),
                    fontSize: 11.5,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              if (alert != null)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 3,
                  ),
                  decoration: BoxDecoration(
                    color: kDanger,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    alert.isOverdue
                        ? tr(context, 'Late', 'متأخر')
                        : tr(
                            context,
                            'Remaining {value}',
                            'متبقي {value}',
                            <String, Object?>{'value': countdown(remaining)},
                          ),
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 10.5,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            '${weekdayLabel(session.date, Localizations.localeOf(context).languageCode)} '
            '${session.startTime} - ${session.endTime}',
            style: const TextStyle(
              color: Colors.white,
              fontSize: 18,
              fontWeight: FontWeight.w900,
            ),
          ),
          const SizedBox(height: 8),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              const Icon(Icons.place_outlined, color: Colors.white70, size: 16),
              const SizedBox(width: 5),
              Expanded(
                child: Text(
                  tr(
                    context,
                    'Where: {value}',
                    'أين: {value}',
                    <String, Object?>{'value': session.where},
                  ),
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 12.5,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              const Icon(Icons.groups_outlined,
                  color: Colors.white70, size: 16),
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
                    color: Colors.white,
                    fontSize: 12.5,
                    height: 1.3,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          if (alert != null)
            Text(
              alert.message,
              style: TextStyle(
                color: Colors.white.withValues(alpha: 0.92),
                fontSize: 11,
                height: 1.3,
              ),
            )
          else if (session.isToday)
            Text(
              tr(
                context,
                'The attendance register has not been opened for this class yet.',
                'لم يتم فتح كشف الغياب بعد لهذه الحصة.',
              ),
              style: TextStyle(
                color: Colors.white.withValues(alpha: 0.85),
                fontSize: 11,
              ),
            ),
          const SizedBox(height: 10),
          if (session.isToday)
            FilledButton.icon(
              onPressed: () => _open(
                SessionQrScreen(session: session),
                refreshOnReturn: true,
              ),
              icon: const Icon(Icons.qr_code_2),
              label: Text(
                tr(
                  context,
                  'Attendance QR and group register',
                  'QR الحضور وكشف الفوج',
                ),
              ),
              style: FilledButton.styleFrom(
                backgroundColor: Colors.white,
                foregroundColor: kEmerald,
              ),
            )
          else
            Text(
              tr(
                context,
                'The QR code will be available on the day of the class.',
                'سيصبح رمز QR متاحاً في يوم الحصة.',
              ),
              style: TextStyle(
                color: Colors.white.withValues(alpha: 0.9),
                fontSize: 11,
              ),
            ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final schedule = _schedule;
    final current = _current();
    final deadlines = schedule?.deadlines ?? const <DeadlineAlert>[];
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 110),
        children: <Widget>[
          if (_loading)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 32),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (_error != null && schedule == null)
            ErrorView(message: describeError(context, _error), onRetry: _load)
          else ...<Widget>[
            if (deadlines.isNotEmpty)
              Container(
                margin: const EdgeInsets.only(bottom: 12),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: kDanger,
                  borderRadius: BorderRadius.circular(16),
                ),
                child: Row(
                  children: <Widget>[
                    const Icon(Icons.timer_outlined, color: Colors.white),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        tr(
                          context,
                          'You have not opened the attendance register after 15 minutes — you have 5 extra minutes.',
                          'تنبيه: لم تقم بكشف الغياب بعد 15 دقيقة — لديك 5 دقائق إضافية.',
                        ),
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    IconButton(
                      onPressed: () => _open(
                        const ProfessorNotificationsHint(),
                      ),
                      icon: const Icon(Icons.info_outline,
                          color: Colors.white, size: 20),
                    ),
                  ],
                ),
              ),
            if (current != null)
              _sessionCard(current)
            else
              SectionCard(
                child: Text(
                  tr(
                    context,
                    'No upcoming classes are scheduled.',
                    'لا توجد حصص مبرمجة قادمة.',
                  ),
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontSize: 12.5),
                ),
              ),
            const SizedBox(height: 12),
            GridView(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 10,
                mainAxisSpacing: 10,
                childAspectRatio: 1,
              ),
              children: <Widget>[
                AppCard(
                  icon: Icons.qr_code_2,
                  title: tr(
                    context,
                    'Attendance QR and group register',
                    'QR الحضور وكشف الفوج',
                  ),
                  subtitle: tr(
                    context,
                    'Group taught • group risk indicator',
                    'الفوج الذي يدرسه • مؤشر الإقصاء',
                  ),
                  onTap: () {
                    final session = current;
                    if (session == null) {
                      _open(const TeachingScheduleScreen());
                      return;
                    }
                    if (!session.isToday) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(
                            tr(
                              context,
                              'The QR code will be available on the day of the class.',
                              'رمز QR متاح في يوم الحصة فقط.',
                            ),
                          ),
                        ),
                      );
                      return;
                    }
                    _open(
                      SessionQrScreen(session: session),
                      refreshOnReturn: true,
                    );
                  },
                ),
                AppCard(
                  icon: Icons.calendar_month_outlined,
                  title: tr(context, 'Timetable', 'جدول التدريس'),
                  subtitle: tr(
                    context,
                    'Rooms, times, and groups',
                    'القاعات والأوقات والأفواج',
                  ),
                  onTap: () => _open(
                    const TeachingScheduleScreen(),
                    refreshOnReturn: true,
                  ),
                ),
                AppCard(
                  icon: Icons.campaign_outlined,
                  title: tr(
                      context, 'Urgent group announcement', 'إعلان عاجل للفوج'),
                  subtitle: tr(
                    context,
                    'Instant notification to a section/group',
                    'إشعار فوري لقسم/فوج',
                  ),
                  onTap: () => _open(const QuickAnnouncementScreen()),
                ),
                AppCard(
                  icon: Icons.swap_horiz_outlined,
                  title: tr(
                    context,
                    'Make-up class / room change request',
                    'طلب تعويض / تغيير قاعة',
                  ),
                  subtitle: 'Rattrapage • Changement de salle',
                  onTap: () => _open(const MakeupRequestScreen()),
                ),
                AppCard(
                  icon: Icons.event_busy_outlined,
                  title: tr(context, 'Report an absence', 'إبلاغ عن غياب'),
                  subtitle: tr(
                    context,
                    'Advance absence declaration',
                    'Déclaration d\'absence مسبقة',
                  ),
                  onTap: () => _open(const AbsenceDeclarationScreen()),
                ),
                AppCard(
                  icon: Icons.fact_check_outlined,
                  title: tr(context, 'Absence lists', 'قوائم الغيابات'),
                  subtitle: tr(
                    context,
                    'Attendance register archive',
                    'أرشيف كشف الغياب',
                  ),
                  onTap: () => _open(const AttendanceHistoryScreen()),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}

/// Raccourci vers l'onglet des notifications (bandeau du délai).
class ProfessorNotificationsHint extends StatelessWidget {
  const ProfessorNotificationsHint({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(tr(context, 'Absence alert', 'تنبيه كشف الغياب')),
      ),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(
            tr(
              context,
              'Open Notifications to follow the countdown (5 extra minutes) before absences are recorded automatically.',
              'افتح تبويب الإشعارات لمتابعة العد التنازلي (5 دقائق إضافية) '
                  'قبل تسجيل الغياب تلقائياً.',
            ),
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 13, height: 1.5),
          ),
        ),
      ),
    );
  }
}
