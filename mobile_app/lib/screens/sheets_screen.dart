import 'package:flutter/material.dart';

import '../core/app_scope.dart';
import '../models/attendance_sheet.dart';
import '../services/attendance_service.dart';
import '../utils/french_dates.dart';
import '../widgets/empty_state.dart';
import '../widgets/error_view.dart';
import 'session_qr_screen.dart';

class SheetsScreen extends StatefulWidget {
  const SheetsScreen({super.key});

  @override
  State<SheetsScreen> createState() => _SheetsScreenState();
}

class _SheetsScreenState extends State<SheetsScreen> {
  late Future<List<AttendanceSheet>> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<List<AttendanceSheet>> _load() =>
      AttendanceService(AppScope.read(context).api).sheets();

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
      child: FutureBuilder<List<AttendanceSheet>>(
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
          final sheets = snapshot.data ?? const <AttendanceSheet>[];
          if (sheets.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const <Widget>[
                SizedBox(height: 72),
                EmptyState(
                  icon: Icons.fact_check_outlined,
                  title: 'Aucune feuille de présence',
                  message:
                      'Les feuilles ouvertes par les enseignants apparaîtront ici.',
                ),
              ],
            );
          }
          return ListView.separated(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
            itemCount: sheets.length,
            separatorBuilder: (_, __) => const SizedBox(height: 8),
            itemBuilder: (context, index) {
              final sheet = sheets[index];
              return _SheetCard(
                sheet: sheet,
                onTap: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => SessionQrScreen(sheet: sheet),
                  ),
                ),
              );
            },
          );
        },
      ),
    );
  }
}

class _SheetCard extends StatelessWidget {
  const _SheetCard({required this.sheet, required this.onTap});

  final AttendanceSheet sheet;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final date = sheet.sessionDate;

    return InkWell(
      borderRadius: BorderRadius.circular(16),
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: scheme.surfaceContainerHighest.withOpacity(0.4),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: scheme.outlineVariant),
        ),
        child: Row(
          children: <Widget>[
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: sheet.qrActive
                    ? scheme.primaryContainer
                    : scheme.surfaceContainerHighest,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(
                sheet.qrActive ? Icons.qr_code_2 : Icons.fact_check_outlined,
                color: sheet.qrActive
                    ? scheme.onPrimaryContainer
                    : scheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    sheet.moduleLabel.isEmpty ? 'Séance' : sheet.moduleLabel,
                    style: theme.textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    <String>[
                      if (date != null) fullDate(date),
                      if (sheet.groupLabel.isNotEmpty) sheet.groupLabel,
                    ].join(' • '),
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: scheme.onSurfaceVariant,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    <String>[
                      sheet.isOpen ? 'Ouverte' : 'Fermée',
                      if (sheet.qrActive) 'QR actif',
                      if (sheet.method.isNotEmpty) sheet.method,
                    ].join(' • '),
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: sheet.qrActive ? scheme.primary : scheme.onSurfaceVariant,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ),
            const Icon(Icons.chevron_right),
          ],
        ),
      ),
    );
  }
}
