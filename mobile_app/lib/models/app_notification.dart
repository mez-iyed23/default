import '../utils/json_utils.dart';

/// Notification in-app (étudiant et professeur).
class AppNotification {
  const AppNotification({
    required this.id,
    required this.title,
    required this.message,
    required this.category,
    required this.level,
    required this.isRead,
    this.createdAt,
    this.targetType = '',
    this.targetId = '',
    this.payload = const <String, dynamic>{},
  });

  final int id;
  final String title;
  final String message;
  final String category;
  final String level;
  final bool isRead;
  final DateTime? createdAt;
  final String targetType;
  final String targetId;
  final Map<String, dynamic> payload;

  /// Les alertes urgentes (délai de kachf el-ghiyab) déclenchent une
  /// notification système ; les informations ordinaires restent in-app.
  bool get isUrgent {
    final grade = level.toLowerCase();
    return grade == 'error' || grade == 'critical' || grade == 'danger';
  }

  AppNotification copyWith({bool? isRead}) => AppNotification(
        id: id,
        title: title,
        message: message,
        category: category,
        level: level,
        isRead: isRead ?? this.isRead,
        createdAt: createdAt,
        targetType: targetType,
        targetId: targetId,
        payload: payload,
      );

  factory AppNotification.fromJson(Map<String, dynamic> json) =>
      AppNotification(
        id: asInt(json['id']),
        title: (json['title'] ?? '').toString(),
        message: (json['message'] ?? '').toString(),
        category: (json['category'] ?? '').toString(),
        level: (json['level'] ?? '').toString(),
        isRead: asBool(json['is_read']),
        createdAt: asDate(json['created_at']),
        targetType: (json['target_type'] ?? '').toString(),
        targetId: (json['target_id'] ?? '').toString(),
        payload: asStringMap(json['payload']),
      );
}

/// Réponse de `GET /api/v1/mobile/notifications/`.
class NotificationFeed {
  const NotificationFeed({
    required this.items,
    required this.unread,
    required this.count,
  });

  final List<AppNotification> items;
  final int unread;
  final int count;

  factory NotificationFeed.fromJson(Map<String, dynamic> json) {
    final items = asList(json['notifications'] ?? json['results'])
        .map((item) => AppNotification.fromJson(asStringMap(item)))
        .toList();
    return NotificationFeed(
      items: items,
      unread: asInt(json['unread']),
      count: asInt(json['count'], items.length),
    );
  }
}
