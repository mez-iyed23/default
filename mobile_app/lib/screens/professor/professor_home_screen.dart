import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/app_scope.dart';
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
    final today = sessions.where((session) => session.isToday).toList();
    if (today.isNotEmpty) {
      return today.first;
    }
    final upcoming = sessions
        .where((session) =>
            session.date != null &&
            !session.date!.isBefore(DateTime.now()))
        .toList();
    return upcoming.isEmpty ? null : upcoming.first;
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
                      ? 'الحصة الحالية / القادمة — متى'
                      : 'الحصة القادمة — متى',
                  style: TextStyle(
                    color: Colors.white.withOpacity(0.9),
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
                        ? 'متأخر'
                        : 'متبقي ${countdown(remaining)}',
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
            '${session.weekdayLabel} ${session.startTime} - ${session.endTime}',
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
                  'أين: ${session.where}',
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
              const Icon(Icons.groups_outlined, color: Colors.white70, size: 16),
              const SizedBox(width: 5),
              Expanded(
                child: Text(
                  'من: ${session.who}',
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
                color: Colors.white.withOpacity(0.92),
                fontSize: 11,
                height: 1.3,
              ),
            )
          else if (session.isToday)
            Text(
              'لم يتم فتح كشف الغياب بعد لهذه الحصة.',
              style: TextStyle(
                color: Colors.white.withOpacity(0.85),
                fontSize: 11,
              ),
            ),
          const SizedBox(height: 10),
          FilledButton.icon(
            onPressed: () => _open(
              SessionQrScreen(session: session),
              refreshOnReturn: true,
            ),
            icon: const Icon(Icons.qr_code_2),
            label: const Text('QR الحضور وكشف الفوج'),
            style: FilledButton.styleFrom(
              backgroundColor: Colors.white,
              foregroundColor: kEmerald,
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
            ErrorView(message: describeError(_error), onRetry: _load)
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
                    const Expanded(
                      child: Text(
                        'تنبيه: لم تقم بكشف الغياب بعد 15 دقيقة — لديك 5 دقائق إضافية.',
                        style: TextStyle(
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
              const SectionCard(
                child: Text(
                  'لا توجد حصص مبرمجة قادمة.',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 12.5),
                ),
              ),
            const SizedBox(height: 12),
            GridView(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate:
                  const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 12,
                mainAxisSpacing: 12,
                childAspectRatio: 0.9,
              ),
              children: <Widget>[
                AppCard(
                  icon: Icons.qr_code_2,
                  title: 'QR الحضور وكشف الفوج',
                  subtitle: 'الفوج الذي يدرسه • مؤشر الإقصاء',
                  onTap: () {
                    final session = current;
                    if (session == null) {
                      _open(const TeachingScheduleScreen());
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
                  title: 'جدول التدريس',
                  subtitle: 'القاعات والأوقات والأفواج',
                  onTap: () => _open(
                    const TeachingScheduleScreen(),
                    refreshOnReturn: true,
                  ),
                ),
                AppCard(
                  icon: Icons.campaign_outlined,
                  title: 'إعلان عاجل للفوج',
                  subtitle: 'إشعار فوري لقسم/فوج',
                  onTap: () => _open(const QuickAnnouncementScreen()),
                ),
                AppCard(
                  icon: Icons.swap_horiz_outlined,
                  title: 'طلب تعويض / تغيير قاعة',
                  subtitle: 'Rattrapage • Changement de salle',
                  onTap: () => _open(const MakeupRequestScreen()),
                ),
                AppCard(
                  icon: Icons.event_busy_outlined,
                  title: 'إبلاغ عن غياب',
                  subtitle: 'Déclaration d\'absence مسبقة',
                  onTap: () => _open(const AbsenceDeclarationScreen()),
                ),
                AppCard(
                  icon: Icons.fact_check_outlined,
                  title: 'قوائم الغيابات',
                  subtitle: 'أرشيف كشف الغياب',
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
      appBar: AppBar(title: const Text('تنبيه كشف الغياب')),
      body: const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            'افتح تبويب الإشعارات لمتابعة العد التنازلي (5 دقائق إضافية) '
            'قبل تسجيل الغياب تلقائياً.',
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 13, height: 1.5),
          ),
        ),
      ),
    );
  }
}
