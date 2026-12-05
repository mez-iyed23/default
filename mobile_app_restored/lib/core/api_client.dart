import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import 'api_exception.dart';
import 'app_config.dart';

/// Client HTTP Dio du backend R2 Pédagogie.
///
/// Authentification par jeton DRF : en-tête `Authorization: Token <clé>`
/// (voir `POST /api/v1/auth/login/`).
class ApiClient {
  ApiClient({required String baseUrl, this.token}) {
    _dio = Dio(
      BaseOptions(
        baseUrl: AppConfig.normalizeBaseUrl(baseUrl),
        connectTimeout: const Duration(seconds: 15),
        receiveTimeout: const Duration(seconds: 25),
        responseType: ResponseType.json,
        headers: <String, dynamic>{'Accept': 'application/json'},
        // Les erreurs 4xx sont traitées par `_toException` (enveloppe P1).
        validateStatus: (status) => status != null && status < 500,
      ),
    );
  }

  late final Dio _dio;
  String? token;

  String get baseUrl => _dio.options.baseUrl;

  set baseUrl(String value) {
    _dio.options.baseUrl = AppConfig.normalizeBaseUrl(value);
  }

  bool get hasToken => token != null && token!.isNotEmpty;

  Map<String, dynamic> get _requestHeaders => <String, dynamic>{
        if (hasToken) 'Authorization': 'Token $token',
      };

  Future<dynamic> get(String path, {Map<String, String>? query}) {
    return _send(
      () => _dio.get<dynamic>(
        path,
        queryParameters: query,
        options: Options(headers: _requestHeaders),
      ),
    );
  }

  Future<Uint8List> getBytes(String path) async {
    final data = await _send(
      () => _dio.get<List<int>>(
        path,
        options: Options(
          headers: _requestHeaders,
          responseType: ResponseType.bytes,
        ),
      ),
    );
    if (data is Uint8List) {
      return data;
    }
    if (data is List<int>) {
      return Uint8List.fromList(data);
    }
    throw const ApiException('استجابة الملف غير صالحة.');
  }

  Future<dynamic> post(String path, {Object? body}) {
    return _send(
      () => _dio.post<dynamic>(
        path,
        data: body,
        options: Options(
          headers: <String, dynamic>{
            ..._requestHeaders,
            'Content-Type': 'application/json',
          },
        ),
      ),
    );
  }

  Future<dynamic> _send(Future<Response<dynamic>> Function() send) async {
    Response<dynamic> response;
    try {
      response = await send();
    } on DioException catch (error) {
      throw _mapDio(error);
    }

    final status = response.statusCode ?? 0;
    if (status >= 200 && status < 300) {
      return response.data;
    }
    throw _toException(_decodeErrorPayload(response.data), status);
  }

  dynamic _decodeErrorPayload(dynamic data) {
    if (data is! List<int>) {
      return data;
    }
    final text = utf8.decode(data, allowMalformed: true);
    try {
      return jsonDecode(text);
    } on FormatException {
      return text;
    }
  }

  ApiException _mapDio(DioException error) {
    switch (error.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
        return const ApiException(
          'الخادم لا يستجيب. تحقق من عنوان الخادم في الإعدادات.',
        );
      case DioExceptionType.transformTimeout:
        return const ApiException('استغرق تجهيز استجابة الخادم وقتاً طويلاً.');
      case DioExceptionType.connectionError:
        return const ApiException(
          'تعذر الاتصال بالخادم. تحقق من عنوان الخادم وشبكة Wi-Fi.',
        );
      case DioExceptionType.badCertificate:
        return const ApiException(
            'رفض الخادم الاتصال الآمن (شهادة غير صالحة).');
      case DioExceptionType.cancel:
        return const ApiException('تم إلغاء الطلب.');
      case DioExceptionType.badResponse:
        final response = error.response;
        if (response != null) {
          return _toException(response.data, response.statusCode ?? 0);
        }
        return const ApiException('استجابة غير صالحة من الخادم.');
      case DioExceptionType.unknown:
        return ApiException('تعذر الاتصال بالخادم: ${error.message ?? ''}');
    }
  }

  ApiException _toException(dynamic decoded, int status) {
    if (decoded is Map) {
      final map = decoded.map((key, value) => MapEntry(key.toString(), value));
      final envelope = map['error'];
      if (envelope is Map) {
        return ApiException(
          (envelope['message'] ?? 'خطأ $status').toString(),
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
    }

    if (decoded is String &&
        decoded.trim().isNotEmpty &&
        decoded.length < 300) {
      return ApiException(decoded.trim(), statusCode: status);
    }

    if (status == 401) {
      return const ApiException('انتهت الجلسة. أعد تسجيل الدخول.',
          statusCode: 401);
    }
    if (status == 403) {
      return const ApiException('دورك لا يسمح بهذا الإجراء.', statusCode: 403);
    }
    if (status == 409) {
      return const ApiException('العملية تتعارض مع الحالة الحالية.',
          statusCode: 409);
    }
    return ApiException('خطأ $status', statusCode: status);
  }
}
