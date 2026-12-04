import 'package:flutter/material.dart';

import '../core/api_exception.dart';
import '../core/app_config.dart';
import '../core/app_scope.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final TextEditingController _server;
  bool _saving = false;
  bool _testing = false;
  String? _message;
  bool _isError = false;

  @override
  void initState() {
    super.initState();
    _server = TextEditingController(text: AppScope.read(context).store.baseUrl);
  }

  @override
  void dispose() {
    _server.dispose();
    super.dispose();
  }

  void _notify(String message, {bool isError = false}) {
    if (!mounted) {
      return;
    }
    setState(() {
      _message = message;
      _isError = isError;
    });
  }

  Future<void> _save() async {
    if (!AppConfig.isValidBaseUrl(_server.text)) {
      _notify('Adresse invalide (ex. http://192.168.1.20:8000).', isError: true);
      return;
    }
    setState(() => _saving = true);
    try {
      await AppScope.read(context).updateBaseUrl(_server.text);
      _notify('Adresse du serveur enregistrée.');
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  Future<void> _test() async {
    setState(() => _testing = true);
    final api = AppScope.read(context).api;
    try {
      await api.get('/api/v1/health/');
      _notify('Serveur joignable.');
    } on ApiException catch (error) {
      _notify(error.message, isError: true);
    } catch (_) {
      _notify('Serveur injoignable.', isError: true);
    } finally {
      if (mounted) {
        setState(() => _testing = false);
      }
    }
  }

  Future<void> _signOut() async {
    final state = AppScope.read(context);
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Se déconnecter'),
        content: const Text('Vous devrez saisir à nouveau vos identifiants.'),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: const Text('Se déconnecter'),
          ),
        ],
      ),
    );
    if (confirmed != true) {
      return;
    }
    await state.signOut();
    if (!mounted) {
      return;
    }
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final session = state.session;

    return Scaffold(
      appBar: AppBar(title: const Text('Réglages')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: <Widget>[
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: theme.colorScheme.primaryContainer,
              borderRadius: BorderRadius.circular(16),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  state.displayName.isEmpty ? 'Compte' : state.displayName,
                  style: theme.textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: theme.colorScheme.onPrimaryContainer,
                  ),
                ),
                if (session != null) ...[
                  const SizedBox(height: 4),
                  Text(
                    session.user.matricule,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onPrimaryContainer,
                    ),
                  ),
                ],
                const SizedBox(height: 10),
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: <Widget>[
                    for (final role in state.roles)
                      Chip(
                        label: Text(role),
                        visualDensity: VisualDensity.compact,
                      ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 24),
          Text('Serveur', style: theme.textTheme.titleSmall),
          const SizedBox(height: 8),
          TextField(
            controller: _server,
            keyboardType: TextInputType.url,
            autocorrect: false,
            decoration: const InputDecoration(
              labelText: 'Adresse de l\'API',
              hintText: 'http://192.168.1.20:8000',
              prefixIcon: Icon(Icons.dns_outlined),
              helperText:
                  'Émulateur : http://10.0.2.2:8000 — téléphone : IP LAN du PC.',
              helperMaxLines: 2,
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: <Widget>[
              Expanded(
                child: FilledButton.icon(
                  onPressed: _saving ? null : _save,
                  icon: const Icon(Icons.save_outlined),
                  label: Text(_saving ? 'Enregistrement…' : 'Enregistrer'),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: _testing ? null : _test,
                  icon: const Icon(Icons.wifi_tethering),
                  label: Text(_testing ? 'Test…' : 'Tester'),
                ),
              ),
            ],
          ),
          if (_message != null) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: _isError
                    ? theme.colorScheme.errorContainer
                    : theme.colorScheme.secondaryContainer,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Text(
                _message!,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: _isError
                      ? theme.colorScheme.onErrorContainer
                      : theme.colorScheme.onSecondaryContainer,
                ),
              ),
            ),
          ],
          const SizedBox(height: 28),
          OutlinedButton.icon(
            onPressed: _signOut,
            style: OutlinedButton.styleFrom(
              foregroundColor: theme.colorScheme.error,
              minimumSize: const Size.fromHeight(48),
            ),
            icon: const Icon(Icons.logout),
            label: const Text('Se déconnecter'),
          ),
        ],
      ),
    );
  }
}
