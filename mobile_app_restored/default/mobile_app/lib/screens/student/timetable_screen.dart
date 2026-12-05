import 'dart:convert';

import 'package:flutter/material.dart';

import '../../core/app_scope.dart';
import '../../models/student_data.dart';
import '../../theme.dart';
import '../../utils/dates.dart';
import '../../widgets/common.dart';

class StudentTimetableScreen extends StatefulWidget {
  const StudentTimetableScreen({super.key});

  @override
  State<StudentTimetableScreen> createState() =>
      _StudentTimetableScreenState();
}

class _StudentTimetableScreenState extends State<StudentTimetableScreen> {
  DateTime _anchor = DateTime.now();
  TimetableWeek? _week;
  bool _offline = false;
  bool _loading = true;
  Object? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final state = AppScope.read(context);
    if (mounted) {
      setState(() {
        _loading = _week == null;
        _error = null;
      });
    }
    try {
      final raw = await state.student.timetableRaw(date: _anchor);
      await state.store.saveTimetableCache(jsonEncode(raw));
      if (!mounted) {
        return;
      }
      setState(() {
        _week = TimetableWeek.fromJson(raw);
        _offline = false;
        _loading = false;
      });
    } catch (error) {
      final cached = await state.store.readTimetableCache();
      if (cached != null && cached.isNotEmpty) {
        try {
          final decoded = jsonDecode(cached);
          if (decoded is Map) {
            final map =
                decoded.map((key, value) => MapEntry(key.toString(), value));
            if (mounted) {
              setState(() {
                _week = TimetableWeek.fromJson(map);
                _offline = true;
                _loading = false;
              });
            }
            return;
          }
        } catch (_) {
          // Cache illisible : on retombe sur l'erreur réseau.
        }
      }
      if (!mounted) {
        return;
      }
      setState(() {
        _error = error;
        _loading = false;
      });
    }
  }

  void _shift(int weeks) {
    setState(() => _anchor = _anchor.add(Duration(days: 7 * weeks)));
    _load();
  }

  Color _typeColor(String type) {
    switch (type.toUpperCase()) {
      case 'CM':
        return kEmerald;
      case 'TD':
        return const Color(0xFF3B7BBF);
      case 'TP':
        return const Color(0xFF7A5AB8);
      case 'EMD':
        return kDanger;
      default:
        return kCharcoal;
    }
  }

  @override
  Widget build(BuildContext context) {
    final week = _week;
    return Scaffold(
      appBar: AppBar(
        title: Text(
          week == null
              ? 'الجدول الزمني'
              : weekRangeLabel(week.weekStart, week.weekEnd),
        ),
        actions: <Widget>[
          IconButton(
            tooltip: 'الأسبوع السابق',
            onPressed: () => _shift(-1),
            icon: const Icon(Icons.chevron_left),
          ),
          IconButton(
            tooltip: 'الأسبوع التالي',
            onPressed: () => _shift(1),
            icon: const Icon(Icons.chevron_right),
          ),
        ],
      ),
      body: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null && week == null) {
            return ErrorView(
              message: describeError(_error),
              onRetry: _load,
            );
          }
          final days = week?.activeDays ?? const <TimetableDay>[];
          return RefreshIndicator(
            onRefresh: _load,
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
              children: <Widget>[
                if (_offline)
                  Container(
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: kAmber.withOpacity(0.14),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: kAmber.withOpacity(0.5)),
                    ),
                    child: const Row(
                      children: <Widget>[
                        Icon(Icons.cloud_off_outlined,
                            size: 16, color: kAmber),
                        SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            'عرض من الذاكرة المحلية — تعذر تحديث الجدول.',
                            style: TextStyle(fontSize: 11.5),
                          ),
                        ),
                      ],
                    ),
                  ),
                if (days.isEmpty)
                  const EmptyState(
                    icon: Icons.event_available_outlined,
                    title: 'لا توجد حصص هذا الأسبوع',
                    message: 'استخدم الأسهم لعرض أسبوع آخر.',
                  ),
                for (final day in days) ...<Widget>[
                  Padding(
                    padding: const EdgeInsets.only(bottom: 6, top: 4),
                    child: Row(
                      children: <Widget>[
                        Text(
                          weekdayLabel(day.date),
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            fontSize: 13,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          shortDay(day.date),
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
                  for (final session in day.sessions)
                    Container(
                      margin: const EdgeInsets.only(bottom: 8),
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: surfaceCard(context),
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(
                          color: Theme.of(context)
                              .colorScheme
                              .outlineVariant,
                        ),
                      ),
                      child: Row(
                        children: <Widget>[
                          Container(
                            width: 4,
                            height: 42,
                            decoration: BoxDecoration(
                              color: _typeColor(session.type),
                              borderRadius: BorderRadius.circular(3),
                            ),
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: <Widget>[
                                Text(
                                  '${session.moduleCode} — ${session.moduleName}',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w700,
                                    fontSize: 13,
                                  ),
                                ),
                                const SizedBox(height: 3),
                                Text(
                                  <String>[
                                    session.startTime,
                                    session.endTime,
                                  ].join(' - '),
                                  style: TextStyle(
                                    fontSize: 11.5,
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
                                label: session.type,
                                color: _typeColor(session.type),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                session.roomCode.isEmpty
                                    ? '—'
                                    : session.roomCode,
                                style: const TextStyle(fontSize: 11),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                ],
              ],
            ),
          );
        },
      ),
    );
  }
}
