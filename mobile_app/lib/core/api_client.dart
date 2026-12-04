import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import 'api_exception.dart';
import 'app_config.dart';

/// Client HTTP minimal pour l'API DRF du backend R2 Pédagogie.
///
/// Authentification par jeton : en-tête `Authorization: Token <clé>`
/// (voir `POST /api/v1/auth/login/`).
class ApiClient {
  ApiClient({required String baseUrl, this.token})
      : baseUrl = AppConfig.normalizeBaseUrl(baseUrl);

  static const Duration _timeout = Duration(seconds: 20);

  String baseUrl;
  String? token;

  bool get hasToken => token != null && token!.isNotEmpty;

  Map<String, String> get _headers => <String, String>{
        'Accept': 'application/json',
        if (hasToken) 'Authorization': 'Token $token',
      };

  Future<dynamic> get(
    String path, {
    Map<String, String>? query,
    Duration timeout = _timeout,
  }) {
    final uri = _uri(path, query);
    return _run(() => http.get(uri, headers: _headers).timeout(timeout));
  }

  Future<dynamic> post(
    String path, {
    Object? body,
    Map<String, String>? query,
    Duration timeout = _timeout,
  }) {
    final uri = _uri(path, query);
    return _run(
      () => http
          .post(
            uri,
            headers: <String, String>{
              ..._headers,
              'Content-Type': 'application/json',
            },
            body: body == null ? null : jsonEncode(body),
          )
          .timeout(timeout),
    );
  }

  Uri _uri(String path, Map<String, String>? query) {
    final uri = Uri.parse('$baseUrl$path');
    if (query == null || query.isEmpty) {
      return uri;
    }
    return uri.replace(queryParameters: query);
  }

  Future<dynamic> _run(Future<http.Response> Function() send) async {
    http.Response response;
    try {
      response = await send();
    } on TimeoutException {
      throw const ApiException(
        'Le serveur ne répond pas. Vérifiez son adresse dans les réglages.',
      );
    } on SocketException {
      throw const ApiException(
        'Serveur injoignable. Vérifiez l\'adresse du serveur et le réseau Wi-Fi.',
      );
    } on http.ClientException {
      throw const ApiException('Connexion au serveur impossible.');
    } on HandshakeException {
      throw const ApiException(
        'Connexion sécurisée refusée par le serveur (certificat invalide).',
      );
    }

    final status = response.statusCode;
    if (status == 204) {
      return null;
    }

    dynamic decoded;
    if (response.bodyBytes.isNotEmpty) {
      try {
        decoded = jsonDecode(utf8.decode(response.bodyBytes));
      } catch (_) {
        decoded = utf8.decode(response.bodyBytes, allowMalformed: true);
      }
    }

    if (status >= 200 && status < 300) {
      return decoded;
    }
    throw _toException(decoded, status);
  }

  ApiException _toException(dynamic decoded, int status) {
    final map = decoded is Map ? decoded : const <dynamic, dynamic>{};
    final envelope = map['error'];
    if (envelope is Map) {
      return ApiException(
        (envelope['message'] ?? 'Erreur $status').toString(),
        statusCode: status,
        code: envelope['code']?.toString(),
        details: envelope['details'],
      );
    }

    final detail = map['detail'];
    if (detail is String && detail.isNotEmpty) {
      return ApiException(detail, statusCode: status);
    }

    final fieldErrors = <String>[];
    map.forEach((key, value) {
      if (key == 'error') {
        return;
      }
      if (value is List && value.isNotEmpty) {
        fieldErrors.add('$key : ${value.join(', ')}');
      } else if (value is String && value.isNotEmpty) {
        fieldErrors.add('$key : $value');
      }
    });
    if (fieldErrors.isNotEmpty) {
      return ApiException(fieldErrors.join('\n'), statusCode: status);
    }

    if (decoded is String && decoded.trim().isNotEmpty && decoded.length < 300) {
      return ApiException(decoded.trim(), statusCode: status);
    }

    if (status == 401) {
      return const ApiException(
        'Session expirée. Reconnectez-vous.',
        statusCode: 401,
      );
    }
    if (status == 403) {
      return const ApiException(
        'Votre rôle ne permet pas cette action.',
        statusCode: 403,
      );
    }
    return ApiException('Erreur $status', statusCode: status);
  }
}
