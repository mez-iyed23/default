import '../core/api_client.dart';
import '../models/app_notification.dart';
import '../utils/json_utils.dart';

/// Boîte de réception de l'utilisateur connecté (étudiant ou professeur).
class NotificationService {
  NotificationService(this.api);

  final ApiClient api;

  /// `GET /api/v1/mobile/notifications/`
  Future<NotificationFeed> list() async {
    return NotificationFeed.fromJson(
      asStringMap(await api.get('/api/v1/mobile/notifications/')),
    );
  }

  /// `GET /api/v1/notifications/unread-count/`
  Future<int> unreadCount() async {
    final payload = asStringMap(
      await api.get('/api/v1/notifications/unread-count/'),
    );
    return asInt(payload['unread']);
  }

  /// `POST /api/v1/mobile/notifications/{id}/read/`
  Future<void> markRead(int id) async {
    await api.post('/api/v1/mobile/notifications/$id/read/');
  }

  /// `POST /api/v1/mobile/notifications/read-all/`
  Future<void> markAllRead() async {
    await api.post('/api/v1/mobile/notifications/read-all/');
  }
}
