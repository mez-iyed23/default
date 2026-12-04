import 'package:flutter/material.dart';

import '../core/app_scope.dart';
import '../models/absence.dart';
import '../services/attendance_service.dart';
import '../utils/french_dates.dart';
import '../widgets/empty_state.dart';
import '../widgets/error_view.dart';

class AbsencesScreen extends StatefulWidget {
  const AbsencesScreen({super.key});

  @override
  State<AbsencesScreen> createState() => _AbsencesScreenState();
}

class _AbsencesScreenState extends State<AbsencesScreen> {
  late Future<List<Absence>> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<List<Absence>> _load() =>
      AttendanceService(AppScope.read(context).api).myAbsences();

  Future<void> _refresh() async {
    final future = _load();
    setState(() => _future = future);
    try {
      await future;
    } catch (_) {
      // L'erreur est rendue par le FutureBuilder.
    }
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _refresh,
      child: FutureBuilder<List<Absence>>(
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
          final absences = snapshot.data ?? const <Absence>[];
          if (absences.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const <Widget>[
                SizedBox(height: 72),
                EmptyState(
                  icon: Icons.verified_outlined,
                  title: 'Aucune absence',
                  message: 'Votre assiduité est à jour.',
                ),
              ],
            );
          }
          return ListView.separated(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
            itemCount: absences.length + 1,
            separatorBuilder: (_, __) => const SizedBox(height: 8),
            itemBuilder: (context, index) {
              if (index == 0) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Text(
                    '${absences.length} absence(s) enregistrée(s)',
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                );
              }
              return _AbsenceCard(absence: absences[index - 1]);
            },
          );
        },
      ),
    );
  }
}

class _AbsenceCard extends StatelessWidget {
  const _AbsenceCard({required this.absence});

  final Absence absence;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final justified = absence.hasJustification;
    final date = absence.sessionDate;

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest.withOpacity(0.4),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: scheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  absence.moduleLabel.isEmpty
                      ? 'Module'
                      : absence.moduleLabel,
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                decoration: BoxDecoration(
                  color: justified
                      ? scheme.tertiaryContainer
                      : scheme.errorContainer,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  justified
                      ? justificationLabel(absence.justificationStatus!)
                      : 'Non justifiée',
                  style: theme.textTheme.labelSmall?.copyWith(
                    color: justified
                        ? scheme.onTertiaryContainer
                        : scheme.onErrorContainer,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            date == null ? 'Date inconnue' : fullDate(date),
            style: theme.textTheme.bodySmall?.copyWith(
              color: scheme.onSurfaceVariant,
            ),
          ),
          if (absence.groupLabel.isNotEmpty)
            Text(
              absence.groupLabel,
              style: theme.textTheme.bodySmall?.copyWith(
                color: scheme.onSurfaceVariant,
              ),
            ),
          if (!justified && absence.deadlineAt != null) ...[
            const SizedBox(height: 6),
            Text(
              absence.canSubmit
                  ? 'Justificatif possible jusqu\'au ${dateTimeLabel(absence.deadlineAt)}'
                  : 'Délai de justification dépassé',
              style: theme.textTheme.bodySmall?.copyWith(
                color: absence.canSubmit ? scheme.primary : scheme.error,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ],
      ),
    );
  }
}
