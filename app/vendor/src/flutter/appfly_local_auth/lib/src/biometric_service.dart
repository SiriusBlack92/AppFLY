import 'package:flet/flet.dart';
import 'dart:convert';
import 'dart:math';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:local_auth/local_auth.dart';
import 'package:local_auth_android/local_auth_android.dart';

/// Cofre de chaves e biometria do AppFLY (digital do aparelho).
class BiometricService extends FletService {
  BiometricService({required super.control});

  final LocalAuthentication _auth = LocalAuthentication();

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_onMethod);
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_onMethod);
    super.dispose();
  }

  Future<dynamic> _onMethod(String name, dynamic args) async {
    switch (name) {
      case "storage_key":
        const storage = FlutterSecureStorage(
          aOptions: AndroidOptions(encryptedSharedPreferences: true, resetOnError: false),
        );
        const keyName = 'appfly-aes-gcm-v1';
        try {
          var key = await storage.read(key: keyName);
          if (key == null) {
            final a = Map<String, dynamic>.from(args as Map);
            if (a['allow_create'] != true) return 'error:key_missing';
            final random = Random.secure();
            key = base64Encode(List<int>.generate(32, (_) => random.nextInt(256)));
            await storage.write(key: keyName, value: key);
          }
          return key;
        } catch (_) {
          return 'error:secure_storage_unavailable';
        }
      case "available":
        try {
          final can = await _auth.canCheckBiometrics;
          final supported = await _auth.isDeviceSupported();
          return (can && supported).toString();
        } catch (e) {
          return "error:$e";
        }
      case "authenticate":
        final a = Map<String, dynamic>.from(args as Map);
        final reason = (a["reason"] as String?) ?? "Confirmar seu acesso";
        try {
          final ok = await _auth.authenticate(
            localizedReason: reason,
            options: const AuthenticationOptions(
              biometricOnly: true,
              stickyAuth: true,
            ),
            authMessages: const <AuthMessages>[
              AndroidAuthMessages(
                signInTitle: "AppFLY",
                biometricHint: "",
                cancelButton: "Usar senha",
              ),
            ],
          );
          return ok.toString();
        } catch (e) {
          return "error:$e";
        }
      default:
        return null;
    }
  }
}
