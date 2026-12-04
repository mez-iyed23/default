import 'package:flutter/material.dart';

import '../models/schedule.dart';

class SessionCard extends StatelessWidget {
  const SessionCard({super.key, required this.session, this.onCancel});

  final ScheduleSession session;
  final VoidCallback? onCancel;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final cancelled = session.isCancelled;
    final muted = cancelled ? scheme.onSurfaceVariant : scheme.onSurface;

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest.withOpacity(0.4),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: cancelled
              ? scheme.error.withOpacity(0.45)
              : scheme.outlineVariant,
        ),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 52,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  session.startTime,
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: muted,
                  ),
                ),
                Text(
                  session.endTime,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: scheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          ),
          Container(
            width: 3,
            height: 56,
            margin: const EdgeInsets.symmetric(horizontal: 10),
            decoration: BoxDecoration(
              color: cancelled ? scheme.error : scheme.primary,
              borderRadius: BorderRadius.circular(4),
            ),
          ),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  session.moduleName.isEmpty ? 'Module' : session.moduleName,
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: muted,
                    decoration: cancelled ? TextDecoration.lineThrough : null,
                  ),
                ),
                const SizedBox(height: 4),
                Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  children: [
                    if (session.sessionTypeLabel.isNotEmpty)
                      _Chip(label: session.sessionTypeLabel),
                    if (session.roomCode.isNotEmpty)
                      _Chip(label: session.roomCode, icon: Icons.meeting_room_outlined),
                    if (session.groupLabel.isNotEmpty)
                      _Chip(label: session.groupLabel, icon: Icons.groups_outlined),
                  ],
                ),
                if (session.teacherName.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(
                    session.teacherName,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: scheme.onSurfaceVariant,
                    ),
                  ),
                ],
                if (cancelled) ...[
                  const SizedBox(height: 6),
                  Text(
                    session.cancellationReason == null ||
                            session.cancellationReason!.isEmpty
                        ? 'Séance annulée'
                        : 'Annulée — ${session.cancellationReason}',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: scheme.error,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ],
            ),
          ),
          if (onCancel != null)
            PopupMenuButton<String>(
              tooltip: 'Options',
              onSelected: (_) => onCancel!(),
              itemBuilder: (context) => const <PopupMenuEntry<String>>[
                PopupMenuItem<String>(
                  value: 'cancel',
                  child: Text('Annuler la séance'),
                ),
              ],
            ),
        ],
      ),
    );
  }
}

class _Chip extends StatelessWidget {
  const _Chip({required this.label, this.icon});

  final String label;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: theme.colorScheme.secondaryContainer,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 12, color: theme.colorScheme.onSecondaryContainer),
            const SizedBox(width: 4),
          ],
          Text(
            label,
            style: theme.textTheme.labelSmall?.copyWith(
              color: theme.colorScheme.onSecondaryContainer,
            ),
          ),
        ],
      ),
    );
  }
}
