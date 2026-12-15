import 'package:flet/flet.dart';

import 'biometric_service.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    switch (control.type) {
      case "appfly_local_auth":
        return BiometricService(control: control);
      default:
        return null;
    }
  }
}
