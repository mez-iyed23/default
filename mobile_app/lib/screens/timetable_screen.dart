import 'package:flutter/material.dart';

import '../core/api_exception.dart';
import '../core/app_scope.dart';
import '../models/schedule.dart';
import '../services/schedule_service.dart';
import '../utils/french_dates.dart';
import '../widgets/empty_state.dart';
import '../widgets/error_view.dart';
import '../widgets/session_card.dart';

class TimetableScreen extends StatefulWidget {
  const TimetableScreen({super.key});

  @override
  State<TimetableScreen> createState() => _TimetableScreenState();
}

class _TimetableScreenState extends State<TimetableScreen> {
  DateTime _anchor = DateTime.now();
  late Future<TimetableWeek> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<TimetableWeek> _load() =>
      ScheduleService(AppScope.read(context).api).week(_anchor);

  Future<void> _refresh() async {
    final future = _load();
    setState(() => _future = future);
    try {
      await future;
    } catch (_) {
      // L'erreur est rendue par le FutureBuilder.
    }
  }

  void _shift(int days) {
    setState(() {
      _anchor = _anchor.add(Duration(days: days));
      _future = _load();
    });
  }

  void _today() {
    setState(() {
      _anchor = DateTime.now();
      _future = _load();
    });
  }

  Future<String?> _askReason() async {
    final controller = TextEditingController();
    final result = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Annuler la séance'),
        content: TextField(
          controller: controller,
          autofocus: true,
          minLines: 2,
          maxLines: 3,
          decoration: const InputDecoration(
            labelText: 'Motif',
            hintText: 'Ex. enseignant indisponible',
          ),
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: const Text('Retour'),
          ),
          FilledButton(
            onPressed: () {
              final value = controller.text.trim();
              if (value.isEmpty) {
                return;
              }
              Navigator.of(dialogContext).pop(value);
            },
            child: const Text('Confirmer'),
          ),
        ],
      ),
    );
    controller.dispose();
    return result;
  }

  Future<void> _cancel(ScheduleSession session) async {
    final reason = await _askReason();
    if (reason == null || !mounted) {
      return;
    }
    final service = ScheduleService(AppScope.read(context).api);
    try {
      await service.cancel(session.id, reason);
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Séance annulée.')),
      );
      await _refresh();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(error.message)),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    return Column(
      children: <Widget>[
        _WeekBar(
          anchor: _anchor,
          onPrevious: () => _shift(-7),
          onNext: () => _shift(7),
          onToday: _today,
        ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: _refresh,
            child: FutureBuilder<TimetableWeek>(
              future: _future,
              builder: (context, snapshot) {
                if (snapshot.connectionState == ConnectionState.waiting &&
                    !snapshot.hasData) {
                  return const Center(child: CircularProgressIndicator());
                }
                if (snapshot.hasError) {
                  return ErrorView(
                    message: describeError(snapshot.error),
                    onRetry: _refresh,
                  );
                }
                final week = snapshot.data;
                if (week == null || week.isEmpty) {
                  return ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    children: const <Widget>[
                      SizedBox(height: 72),
                      EmptyState(
                        icon: Icons.event_available_outlined,
                        title: 'Aucune séance',
                        message:
                            'Aucune séance programmée pour cette semaine.',
                      ),
                    ],
                  );
                }
                final days = week.daysWithSessions;
                return ListView.builder(
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                  itemCount: days.length + 1,
                  itemBuilder: (context, index) {
                    if (index == 0) {
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 4),
                        child: Text(
                          week.label,
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                      );
                    }
                    final day = days[index - 1];
                    return _DaySection(
                      day: day,
                      date: day.date ??
                          (week.weekStart == null
                              ? null
                              : week.weekStart!.add(
                                  Duration(
                                    days: (day.weekday - 1).clamp(0, 6).toInt(),
                                  ),
                                )),
                      canCancel: state.isAdmin,
                      onCancel: _cancel,
                    );
                  },
                );
              },
            ),
          ),
        ),
      ],
    );
  }
}

class _WeekBar extends StatelessWidget {
  const _WeekBar({
    required this.anchor,
    required this.onPrevious,
    required this.onNext,
    required this.onToday,
  });

  final DateTime anchor;
  final VoidCallback onPrevious;
  final VoidCallback onNext;
  final VoidCallback onToday;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(8, 4, 8, 4),
      child: Row(
        children: <Widget>[
          IconButton(
            onPressed: onPrevious,
            icon: const Icon(Icons.chevron_left),
            tooltip: 'Semaine précédente',
          ),
          Expanded(
            child: Column(
              children: <Widget>[
                Text(
                  'Semaine du ${dayMonth(anchor)}',
                  textAlign: TextAlign.center,
                  style: theme.textTheme.titleSmall,
                ),
                Text(
                  anchor.year.toString(),
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          ),
          TextButton(onPressed: onToday, child: const Text('Aujourd\'hui')),
          IconButton(
            onPressed: onNext,
            icon: const Icon(Icons.chevron_right),
            tooltip: 'Semaine suivante',
          ),
        ],
      ),
    );
  }
}

class _DaySection extends StatelessWidget {
  const _DaySection({
    required this.day,
    required this.date,
    required this.canCancel,
    required this.onCancel,
  });

  final TimetableDay day;
  final DateTime? date;
  final bool canCancel;
  final ValueChanged<ScheduleSession> onCancel;

  bool get _isToday {
    final value = date;
    if (value == null) {
      return false;
    }
    final now = DateTime.now();
    return value.year == now.year &&
        value.month == now.month &&
        value.day == now.day;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final value = date;
    final title = value == null
        ? 'Jour ${day.weekday}'
        : '${weekdayLabel(value)} ${dayMonth(value)}';
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Text(
                title.toUpperCase(),
                style: theme.textTheme.labelLarge?.copyWith(
                  color: theme.colorScheme.primary,
                  fontWeight: FontWeight.w700,
                ),
              ),
              if (_isToday) ...[
                const SizedBox(width: 8),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                  decoration: BoxDecoration(
                    color: theme.colorScheme.primaryContainer,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    'Aujourd\'hui',
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: theme.colorScheme.onPrimaryContainer,
                    ),
                  ),
                ),
              ],
            ],
          ),
          const SizedBox(height: 8),
          for (final session in day.sessions)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: SessionCard(
                session: session,
                onCancel: canCancel ? () => onCancel(session) : null,
              ),
            ),
        ],
      ),
    );
  }
}
