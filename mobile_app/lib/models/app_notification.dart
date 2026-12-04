import '../utils/json_utils.dart';

/// Notification de la boîte de réception (`NotificationSerializer`).
class AppNotification {
  const AppNotification({
    required this.id,
    required this.title,
    required this.message,
    required this.category,
    required this.level,
    required this.isRead,
    this.createdAt,
    this.targetType,
    this.targetId,
  });

  final int id;
  final String title;
  final String message;
  final String category;
  final String level;
  final bool isRead;
  final DateTime? createdAt;
  final String? targetType;
  final int? targetId;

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
      );

  factory AppNotification.fromJson(Map<String, dynamic> json) => AppNotification(
        id: asInt(json['id']),
        title: (json['title'] ?? '').toString(),
        message: (json['message'] ?? '').toString(),
        category: (json['category'] ?? '').toString(),
        level: (json['level'] ?? '').toString(),
        isRead: asBool(json['is_read']) || json['read_at'] != null,
        createdAt: asDate(json['created_at']),
        targetType: json['target_type']?.toString(),
        targetId: json['target_id'] == null ? null : asInt(json['target_id']),
      );
}
