import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../theme.dart';
import '../../widgets/common.dart';

class StudentScanScreen extends StatefulWidget {
  const StudentScanScreen({super.key});

  @override
  State<StudentScanScreen> createState() => _StudentScanScreenState();
}

class _StudentScanScreenState extends State<StudentScanScreen> {
  final MobileScannerController _controller = MobileScannerController(
    detectionSpeed: DetectionSpeed.noDuplicates,
  );
  final TextEditingController _manual = TextEditingController();

  bool _busy = false;
  bool _cameraOff = false;
  String? _error;
  Map<String, dynamic>? _result;

  @override
  void dispose() {
    _controller.dispose();
    _manual.dispose();
    super.dispose();
  }

  Future<void> _submit(String token) async {
    if (_busy) {
      return;
    }
    final value = token.trim();
    if (value.isEmpty) {
      return;
    }
    final state = AppScope.read(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    HapticFeedback.mediumImpact();
    try {
      final result = await state.student.scan(value);
      HapticFeedback.heavyImpact();
      if (!mounted) {
        return;
      }
      setState(() {
        _result = result;
        _manual.clear();
      });
      await _controller.stop();
      _cameraOff = true;
      await state.refreshUnread();
    } catch (error) {
      HapticFeedback.lightImpact();
      if (!mounted) {
        return;
      }
      setState(() => _error = describeError(context, error));
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  void _onDetect(BarcodeCapture capture) {
    if (_busy || _result != null || capture.barcodes.isEmpty) {
      return;
    }
    final raw = capture.barcodes.first.rawValue;
    if (raw == null || raw.isEmpty) {
      return;
    }
    _submit(raw);
  }

  Future<void> _resume() async {
    setState(() {
      _result = null;
      _error = null;
      _cameraOff = false;
    });
    try {
      await _controller.start();
    } catch (_) {
      // Caméra indisponible : la saisie manuelle reste disponible.
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(tr(context, 'QR attendance scanner', 'ماسح QR للحضور')),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: <Widget>[
          if (_result == null) ...<Widget>[
            ClipRRect(
              borderRadius: BorderRadius.circular(20),
              child: SizedBox(
                height: 300,
                child: _cameraOff
                    ? ColoredBox(
                        color: Colors.black12,
                        child: Center(
                          child: Text(
                            tr(context, 'Camera is off', 'الكاميرا متوقفة'),
                            style: const TextStyle(color: Colors.white70),
                          ),
                        ),
                      )
                    : MobileScanner(
                        controller: _controller,
                        onDetect: _onDetect,
                      ),
              ),
            ),
            const SizedBox(height: 8),
            Text(
              tr(
                context,
                'Point the camera at the QR code displayed by the professor.',
                'وجّه الكاميرا إلى رمز QR المعروض عند الأستاذ.',
              ),
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 14),
          ],
          if (_busy)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 8),
              child: LinearProgressIndicator(),
            ),
          if (_error != null) ...<Widget>[
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: theme.colorScheme.errorContainer,
                borderRadius: BorderRadius.circular(14),
              ),
              child: Text(
                _error!,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onErrorContainer,
                ),
              ),
            ),
            const SizedBox(height: 12),
          ],
          if (_result != null) ...<Widget>[
            SectionCard(
              title: tr(context, 'Attendance recorded', 'تم تسجيل الحضور'),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  Row(
                    children: <Widget>[
                      const Icon(Icons.check_circle, color: kEmerald),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          (_result!['module_label'] ??
                                  tr(context, 'Class', 'الحصة'))
                              .toString(),
                          style: const TextStyle(fontWeight: FontWeight.w800),
                        ),
                      ),
                      StatusChip(
                        label: tr(context, 'Present', 'حاضر'),
                        color: kEmerald,
                        icon: Icons.check,
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    tr(
                      context,
                      'Group: {value}',
                      'الفوج: {value}',
                      <String, Object?>{
                        'value': (_result!['group_label'] ?? '—'),
                      },
                    ),
                    style: theme.textTheme.bodySmall,
                  ),
                  Text(
                    tr(
                      context,
                      'Attendees: {value}',
                      'الحاضرون: {value}',
                      <String, Object?>{'value': _result!['registered'] ?? 0},
                    ),
                    style: theme.textTheme.bodySmall,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: _resume,
              icon: const Icon(Icons.qr_code_scanner),
              label: Text(tr(context, 'Scan again', 'مسح مرة أخرى')),
            ),
            const SizedBox(height: 8),
          ],
          SectionCard(
            title: tr(context, 'Enter code manually', 'إدخال يدوي للرمز'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: <Widget>[
                TextField(
                  controller: _manual,
                  autocorrect: false,
                  decoration: InputDecoration(
                    labelText: tr(context, 'QR code', 'رمز QR'),
                    hintText: tr(
                      context,
                      'Example: 12.3456.abcdef',
                      'مثال: 12.3456.abcdef',
                    ),
                    prefixIcon: const Icon(Icons.keyboard_outlined),
                  ),
                ),
                const SizedBox(height: 10),
                OutlinedButton(
                  onPressed: _busy ? null : () => _submit(_manual.text),
                  child: Text(
                    tr(
                      context,
                      'Record attendance with code',
                      'تسجيل الحضور بالرمز',
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
