import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';

import '../core/api_exception.dart';
import '../core/app_scope.dart';
import '../models/attendance_sheet.dart';
import '../models/qr_state.dart';
import '../services/attendance_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/error_view.dart';

class SessionQrScreen extends StatefulWidget {
  const SessionQrScreen({super.key, required this.sheet});

  final AttendanceSheet sheet;

  @override
  State<SessionQrScreen> createState() => _SessionQrScreenState();
}

class _SessionQrScreenState extends State<SessionQrScreen> {
  Timer? _timer;
  QrState? _state;
  String? _error;
  bool _loading = true;
  bool _working = false;

  @override
  void initState() {
    super.initState();
    if (widget.sheet.qrActive) {
      _loadState();
    } else {
      _loading = false;
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  AttendanceService get _service =>
      AttendanceService(AppScope.read(context).api);

  void _schedule() {
    _timer?.cancel();
    final seconds = (_state?.rotationSeconds ?? 10).clamp(4, 60).toInt();
    _timer = Timer(Duration(seconds: seconds), _loadState);
  }

  Future<void> _loadState() async {
    try {
      final data = await _service.qrState(widget.sheet.id);
      if (!mounted) {
        return;
      }
      setState(() {
        _state = data;
        _error = null;
        _loading = false;
      });
      _schedule();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _error = error.message;
        _loading = false;
      });
      _timer?.cancel();
    }
  }

  Future<void> _start() async {
    setState(() {
      _working = true;
      _error = null;
    });
    try {
      final data = await _service.startQr(widget.sheet.id);
      if (!mounted) {
        return;
      }
      setState(() {
        _state = data;
        _loading = false;
      });
      _schedule();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = error.message);
    } finally {
      if (mounted) {
        setState(() => _working = false);
      }
    }
  }

  Future<void> _close() async {
    setState(() => _working = true);
    try {
      await _service.closeQr(widget.sheet.id);
      _timer?.cancel();
      if (!mounted) {
        return;
      }
      setState(() {
        _state = null;
        _error = null;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('QR fermé.')),
      );
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = error.message);
    } finally {
      if (mounted) {
        setState(() => _working = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final state = _state;

    return Scaffold(
      appBar: AppBar(
        title: Text(
          widget.sheet.moduleLabel.isEmpty
              ? 'Feuille de présence'
              : widget.sheet.moduleLabel,
        ),
        actions: <Widget>[
          if (state != null)
            IconButton(
              tooltip: 'Rafraîchir',
              onPressed: _loadState,
              icon: const Icon(Icons.refresh),
            ),
        ],
      ),
      body: _buildBody(theme, state),
    );
  }

  Widget _buildBody(ThemeData theme, QrState? state) {
    final error = _error;
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (error != null) {
      return ErrorView(message: error, onRetry: _loadState);
    }
    if (state == null) {
      return EmptyState(
        icon: Icons.qr_code_2,
        title: 'QR non démarré',
        message:
            'Démarrez le QR pour permettre aux étudiants de scanner leur présence.',
        action: FilledButton.icon(
          onPressed: _working ? null : _start,
          icon: const Icon(Icons.play_arrow),
          label: Text(_working ? 'Démarrage…' : 'Afficher le QR'),
        ),
      );
    }

    return ListView(
      padding: const EdgeInsets.all(24),
      children: <Widget>[
        Center(
          child: Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: theme.colorScheme.outlineVariant),
            ),
            child: state.hasImage
                ? SvgPicture.string(
                    state.svg!,
                    width: 240,
                    height: 240,
                  )
                : const SizedBox(
                    width: 240,
                    height: 240,
                    child: Center(child: Text('QR indisponible')),
                  ),
          ),
        ),
        const SizedBox(height: 20),
        Text(
          state.moduleLabel.isEmpty ? widget.sheet.moduleLabel : state.moduleLabel,
          textAlign: TextAlign.center,
          style: theme.textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w700,
          ),
        ),
        if (state.groupLabel.isNotEmpty)
          Text(
            state.groupLabel,
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
        const SizedBox(height: 16),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: <Widget>[
            _Stat(
              label: 'Enregistrés',
              value: state.registered.toString(),
            ),
            const SizedBox(width: 24),
            _Stat(
              label: 'Renouvellement',
              value: '${state.expiresIn}s',
            ),
          ],
        ),
        const SizedBox(height: 24),
        FilledButton.tonalIcon(
          onPressed: _working ? null : _close,
          icon: const Icon(Icons.stop_circle_outlined),
          label: const Text('Fermer le QR'),
        ),
        const SizedBox(height: 12),
        Text(
          'Le code se renouvelle automatiquement. Les présences scannées '
          'sont visibles immédiatement dans l\'application web.',
          textAlign: TextAlign.center,
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}

class _Stat extends StatelessWidget {
  const _Stat({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      children: <Widget>[
        Text(
          value,
          style: theme.textTheme.headlineSmall?.copyWith(
            fontWeight: FontWeight.w700,
            color: theme.colorScheme.primary,
          ),
        ),
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}
