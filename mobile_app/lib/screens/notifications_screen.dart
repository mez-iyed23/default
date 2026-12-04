import 'package:flutter/material.dart';

import '../core/api_exception.dart';
import '../core/app_scope.dart';
import '../models/app_notification.dart';
import '../utils/french_dates.dart';
import '../widgets/empty_state.dart';
import '../widgets/error_view.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  List<AppNotification>? _items;
  Object? _error;
  bool _loading = true;
  bool _markingAll = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    if (mounted) {
      setState(() {
        _loading = _items == null;
        _error = null;
      });
    }
    try {
      final items = await AppScope.read(context).notifications.list();
      if (!mounted) {
        return;
      }
      setState(() {
        _items = items;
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

  Future<void> _markRead(AppNotification item) async {
    if (item.isRead) {
      return;
    }
    final state = AppScope.read(context);
    try {
      await state.notifications.markRead(item.id);
      if (!mounted) {
        return;
      }
      setState(() {
        final items = _items;
        if (items == null) {
          return;
        }
        final index = items.indexWhere((element) => element.id == item.id);
        if (index >= 0) {
          items[index] = item.copyWith(isRead: true);
        }
      });
      await state.refreshUnread();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(error.message)),
      );
    }
  }

  Future<void> _markAll() async {
    final state = AppScope.read(context);
    setState(() => _markingAll = true);
    try {
      await state.notifications.markAllRead();
      if (!mounted) {
        return;
      }
      setState(() {
        final items = _items;
        if (items == null) {
          return;
        }
        for (var index = 0; index < items.length; index++) {
          items[index] = items[index].copyWith(isRead: true);
        }
      });
      await state.refreshUnread();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(error.message)),
      );
    } finally {
      if (mounted) {
        setState(() => _markingAll = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    final unread = items?.where((item) => !item.isRead).length ?? 0;

    return RefreshIndicator(
      onRefresh: _load,
      child: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null) {
            return ErrorView(message: describeError(_error), onRetry: _load);
          }
          if (items == null || items.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const <Widget>[
                SizedBox(height: 72),
                EmptyState(
                  icon: Icons.notifications_none,
                  title: 'Aucune notification',
                  message: 'Les alertes de vos séances et absences arriveront ici.',
                ),
              ],
            );
          }
          return ListView.separated(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
            itemCount: items.length + 1,
            separatorBuilder: (_, __) => const SizedBox(height: 8),
            itemBuilder: (context, index) {
              if (index == 0) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Row(
                    children: <Widget>[
                      Expanded(
                        child: Text(
                          unread == 0
                              ? 'Tout est lu'
                              : '$unread non lue(s)',
                          style: Theme.of(context).textTheme.titleSmall,
                        ),
                      ),
                      if (unread > 0)
                        TextButton(
                          onPressed: _markingAll ? null : _markAll,
                          child: Text(
                            _markingAll ? 'En cours…' : 'Tout marquer lu',
                          ),
                        ),
                    ],
                  ),
                );
              }
              final item = items[index - 1];
              return _NotificationCard(
                notification: item,
                onTap: () => _markRead(item),
              );
            },
          );
        },
      ),
    );
  }
}

class _NotificationCard extends StatelessWidget {
  const _NotificationCard({required this.notification, required this.onTap});

  final AppNotification notification;
  final VoidCallback onTap;

  Color _levelColor(ColorScheme scheme) {
    switch (notification.level.toUpperCase()) {
      case 'CRITICAL':
      case 'DANGER':
        return scheme.error;
      case 'WARNING':
        return scheme.tertiary;
      default:
        return scheme.primary;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final color = _levelColor(scheme);
    final unread = !notification.isRead;

    return InkWell(
      borderRadius: BorderRadius.circular(16),
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: unread
              ? scheme.primaryContainer.withOpacity(0.35)
              : scheme.surfaceContainerHighest.withOpacity(0.35),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: unread ? color.withOpacity(0.4) : scheme.outlineVariant,
          ),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Container(
              width: 8,
              height: 8,
              margin: const EdgeInsets.only(top: 6),
              decoration: BoxDecoration(
                color: unread ? color : Colors.transparent,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    notification.title,
                    style: theme.textTheme.titleSmall?.copyWith(
                      fontWeight: unread ? FontWeight.w700 : FontWeight.w500,
                    ),
                  ),
                  if (notification.message.isNotEmpty) ...[
                    const SizedBox(height: 4),
                    Text(
                      notification.message,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: scheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                  const SizedBox(height: 6),
                  Text(
                    <String>[
                      if (notification.category.isNotEmpty)
                        notification.category,
                      if (notification.createdAt != null)
                        dateTimeLabel(notification.createdAt),
                    ].join(' • '),
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: scheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
