import 'package:material_ui/material_ui.dart';

import '../l10n/app_strings.dart';

class R2Logo extends StatelessWidget {
  const R2Logo({super.key, this.size = 48});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      padding: EdgeInsets.all(size * 0.04),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(size * 0.18),
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(size * 0.14),
        child: Image.asset(
          'assets/images/ubma_logo.png',
          fit: BoxFit.contain,
          semanticLabel: tr(
            context,
            'Badji Mokhtar University of Annaba',
            'جامعة باجي مختار عنابة',
          ),
        ),
      ),
    );
  }
}
