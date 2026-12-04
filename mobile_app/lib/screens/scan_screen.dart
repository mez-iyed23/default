import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../core/api_exception.dart';
import '../core/app_scope.dart';
import '../models/qr_state.dart';
import '../services/attendance_service.dart';

class ScanScreen extends StatefulWidget {
  const ScanScreen({super.key});

  @override
  State<ScanScreen> createState() => _ScanScreenState();
}

class _ScanScreenState extends State<ScanScreen> {
  late final MobileScannerController _controller;

  bool _busy = false;
  String? _lastToken;
  DateTime? _lastScanAt;
  ScanResult? _result;
  String? _error;

  @override
  void initState() {
    super.initState();
    _controller = MobileScannerController(
      formats: const <BarcodeFormat>[BarcodeFormat.qrCode],
      detectionSpeed: DetectionSpeed.noDuplicates,
    );
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _onDetect(BarcodeCapture capture) async {
    if (_busy) {
      return;
    }
    String? value;
    for (final barcode in capture.barcodes) {
      final raw = barcode.rawValue;
      if (raw != null && raw.trim().isNotEmpty) {
        value = raw.trim();
        break;
      }
    }
    if (value == null) {
      return;
    }
    final now = DateTime.now();
    final last = _lastScanAt;
    if (value == _lastToken &&
        last != null &&
        now.difference(last) < const Duration(seconds: 6)) {
      return;
    }
    _lastToken = value;
    _lastScanAt = now;
    await _submit(value);
  }

  Future<void> _submit(String token) async {
    if (_busy) {
      return;
    }
    final service = AttendanceService(AppScope.read(context).api);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await service.scan(token);
      await HapticFeedback.mediumImpact();
      if (!mounted) {
        return;
      }
      setState(() => _result = result);
    } on ApiException catch (error) {
      await HapticFeedback.heavyImpact();
      if (!mounted) {
        return;
      }
      setState(() => _error = error.message);
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _manualEntry() async {
    final controller = TextEditingController();
    final value = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Saisir le code'),
        content: TextField(
          controller: controller,
          autofocus: true,
          autocorrect: false,
          decoration: const InputDecoration(
            labelText: 'Jeton affiché par l\'enseignant',
            hintText: '12.345.abcdef',
          ),
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () {
              final text = controller.text.trim();
              if (text.isEmpty) {
                return;
              }
              Navigator.of(dialogContext).pop(text);
            },
            child: const Text('Valider'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (value != null && mounted) {
      await _submit(value);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final result = _result;
    final error = _error;

    return Stack(
      children: <Widget>[
        Positioned.fill(
          child: MobileScanner(
            controller: _controller,
            onDetect: _onDetect,
          ),
        ),
        Positioned.fill(
          child: IgnorePointer(
            child: Container(color: Colors.black.withOpacity(0.35)),
          ),
        ),
        Center(
          child: IgnorePointer(
            child: Container(
              width: 240,
              height: 240,
              decoration: BoxDecoration(
                border: Border.all(color: Colors.white, width: 3),
                borderRadius: BorderRadius.circular(24),
              ),
            ),
          ),
        ),
        if (_busy)
          const Center(
            child: CircularProgressIndicator(color: Colors.white),
          ),
        Positioned(
          left: 16,
          right: 16,
          top: 16,
          child: if_(result != null || error != null, () {
            final isError = error != null;
            return Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: isError
                    ? theme.colorScheme.errorContainer
                    : theme.colorScheme.primaryContainer,
                borderRadius: BorderRadius.circular(14),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Icon(
                    isError ? Icons.error_outline : Icons.check_circle_outline,
                    color: isError
                        ? theme.colorScheme.onErrorContainer
                        : theme.colorScheme.onPrimaryContainer,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Text(
                          isError ? 'Scan refusé' : 'Présence enregistrée',
                          style: theme.textTheme.titleSmall?.copyWith(
                            fontWeight: FontWeight.w700,
                            color: isError
                                ? theme.colorScheme.onErrorContainer
                                : theme.colorScheme.onPrimaryContainer,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          isError
                              ? error
                              : '${result?.moduleLabel ?? ''} — ${result?.registered ?? 0} étudiant(s) enregistré(s)',
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: isError
                                ? theme.colorScheme.onErrorContainer
                                : theme.colorScheme.onPrimaryContainer,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            );
          }),
        ),
        Positioned(
          left: 16,
          right: 16,
          bottom: 16,
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: <Widget>[
                  Text(
                    'Scannez le QR affiché par l\'enseignant',
                    style: theme.textTheme.titleSmall,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Le code se renouvelle toutes les 10 secondes. '
                    'Votre présence apparaît immédiatement côté web.',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    children: <Widget>[
                      OutlinedButton.icon(
                        onPressed: _busy ? null : _manualEntry,
                        icon: const Icon(Icons.keyboard_outlined),
                        label: const Text('Saisie manuelle'),
                      ),
                      const SizedBox(width: 8),
                      if (result != null)
                        TextButton(
                          onPressed: () => setState(() => _result = null),
                          child: const Text('Fermer'),
                        ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}

/// Raccourci conditionnel pour garder `Stack.children` lisible.
Widget if_(bool condition, Widget Function() builder) {
  return condition ? builder() : const SizedBox.shrink();
}
