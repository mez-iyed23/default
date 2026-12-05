import 'package:material_ui/material_ui.dart';

import '../core/api_exception.dart';
import '../core/app_config.dart';
import '../core/app_scope.dart';
import '../l10n/app_strings.dart';
import '../theme.dart';
import '../widgets/common.dart';
import '../widgets/r2_logo.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.initialBaseUrl});

  final String initialBaseUrl;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  final TextEditingController _matricule = TextEditingController();
  final TextEditingController _password = TextEditingController();
  late final TextEditingController _server;

  String _portal = 'student';
  bool _obscure = true;
  bool _submitting = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _server = TextEditingController(text: widget.initialBaseUrl);
  }

  @override
  void dispose() {
    _matricule.dispose();
    _password.dispose();
    _server.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    final state = AppScope.read(context);
    FocusScope.of(context).unfocus();
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final url = AppConfig.normalizeBaseUrl(_server.text);
      if (url != state.api.baseUrl) {
        await state.updateBaseUrl(url);
      }
      final session = await state.auth.login(
        matricule: _matricule.text,
        password: _password.text,
        portal: _portal,
      );
      await state.completeSignIn(session);
    } on ApiException catch (error) {
      if (mounted) {
        setState(() => _error = describeError(context, error));
      }
    } catch (error) {
      if (mounted) {
        setState(
          () => _error = tr(
            context,
            'Unable to sign in: {error}',
            'تعذر تسجيل الدخول: {error}',
            <String, Object?>{'error': error},
          ),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  Widget _portalPill({
    required String value,
    required String label,
    required IconData icon,
  }) {
    final selected = _portal == value;
    return Expanded(
      child: GestureDetector(
        onTap: _submitting
            ? null
            : () {
                setState(() {
                  _portal = value;
                  _error = null;
                });
              },
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          padding: const EdgeInsets.symmetric(vertical: 12),
          decoration: BoxDecoration(
            color: selected ? kEmerald : Colors.transparent,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: <Widget>[
              Icon(
                icon,
                size: 18,
                color: selected ? Colors.white : kEmerald,
              ),
              const SizedBox(width: 6),
              Text(
                label,
                style: TextStyle(
                  color: selected ? Colors.white : kEmerald,
                  fontWeight: FontWeight.w700,
                  fontSize: 13,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(22),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    const Align(
                      alignment: AlignmentDirectional.centerEnd,
                      child: LanguagePicker(),
                    ),
                    const SizedBox(height: 8),
                    const Center(child: R2Logo(size: 88)),
                    const SizedBox(height: 18),
                    Text(
                      tr(context, 'Login portals', 'فضاءات تسجيل الدخول'),
                      textAlign: TextAlign.center,
                      style: theme.textTheme.headlineSmall
                          ?.copyWith(fontWeight: FontWeight.w800),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      tr(
                        context,
                        'Choose a portal, then enter your account details',
                        'اختر الفضاء ثم أدخل بيانات حسابك',
                      ),
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                    const SizedBox(height: 22),
                    Container(
                      padding: const EdgeInsets.all(4),
                      decoration: BoxDecoration(
                        color: surfaceCard(context),
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(
                          color: theme.colorScheme.outlineVariant,
                        ),
                      ),
                      child: Row(
                        children: <Widget>[
                          _portalPill(
                            value: 'student',
                            label: tr(context, 'Student portal', 'فضاء الطالب'),
                            icon: Icons.person_outline,
                          ),
                          _portalPill(
                            value: 'professor',
                            label:
                                tr(context, 'Professor portal', 'فضاء الأستاذ'),
                            icon: Icons.co_present_outlined,
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 18),
                    TextFormField(
                      controller: _matricule,
                      textInputAction: TextInputAction.next,
                      autocorrect: false,
                      decoration: InputDecoration(
                        labelText: tr(
                          context,
                          'Registration number (Matricule)',
                          'رقم التسجيل (Matricule)',
                        ),
                        prefixIcon: const Icon(Icons.badge_outlined),
                      ),
                      validator: (value) =>
                          (value == null || value.trim().isEmpty)
                              ? tr(
                                  context,
                                  'Enter your registration number.',
                                  'أدخل رقم التسجيل.',
                                )
                              : null,
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _password,
                      obscureText: _obscure,
                      textInputAction: TextInputAction.done,
                      onFieldSubmitted: (_) {
                        if (!_submitting) {
                          _submit();
                        }
                      },
                      decoration: InputDecoration(
                        labelText: tr(context, 'Password', 'كلمة المرور'),
                        prefixIcon: const Icon(Icons.lock_outline),
                        suffixIcon: IconButton(
                          onPressed: () => setState(() => _obscure = !_obscure),
                          icon: Icon(
                            _obscure
                                ? Icons.visibility_outlined
                                : Icons.visibility_off_outlined,
                          ),
                          tooltip: _obscure
                              ? tr(context, 'Show', 'إظهار')
                              : tr(context, 'Hide', 'إخفاء'),
                        ),
                      ),
                      validator: (value) => (value == null || value.isEmpty)
                          ? tr(
                              context,
                              'Enter your password.',
                              'أدخل كلمة المرور.',
                            )
                          : null,
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _server,
                      keyboardType: TextInputType.url,
                      autocorrect: false,
                      decoration: InputDecoration(
                        labelText:
                            tr(context, 'Server URL (IP:Port)', 'عنوان الخادم'),
                        hintText: 'http://10.0.2.2:8000',
                        prefixIcon: const Icon(Icons.dns_outlined),
                        helperText: tr(
                          context,
                          'Emulator: http://10.0.2.2:8000 — phone: computer IP address',
                          'المحاكي: http://10.0.2.2:8000 — الهاتف: عنوان IP للحاسوب',
                        ),
                        helperMaxLines: 2,
                      ),
                      validator: (value) =>
                          AppConfig.isValidBaseUrl(value ?? '')
                              ? null
                              : tr(
                                  context,
                                  'Invalid URL (example: http://192.168.1.20:8000).',
                                  'عنوان غير صالح (مثال: http://192.168.1.20:8000).',
                                ),
                    ),
                    if (_error != null) ...<Widget>[
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: theme.colorScheme.errorContainer,
                          borderRadius: BorderRadius.circular(14),
                        ),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: <Widget>[
                            Icon(
                              Icons.error_outline,
                              size: 20,
                              color: theme.colorScheme.onErrorContainer,
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                _error!,
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: theme.colorScheme.onErrorContainer,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _submitting ? null : _submit,
                      child: _submitting
                          ? const SizedBox(
                              width: 22,
                              height: 22,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: Colors.white,
                              ),
                            )
                          : Text(
                              _portal == 'student'
                                  ? tr(
                                      context,
                                      'Sign in — student portal',
                                      'تسجيل الدخول — فضاء الطالب',
                                    )
                                  : tr(
                                      context,
                                      'Sign in — professor portal',
                                      'تسجيل الدخول — فضاء الأستاذ',
                                    ),
                            ),
                    ),
                    const SizedBox(height: 14),
                    Text(
                      tr(
                        context,
                        'The account role is checked against the selected portal (A1 student / A2 professor) when connecting to the server.',
                        'يُتحقق من مطابقة دور الحساب للفضاء المختار '
                            '(A1 طالب / A2 أستاذ) عند الاتصال بالخادم.',
                      ),
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
