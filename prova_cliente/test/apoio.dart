// Apoio comum às provas do cliente Flet (Dart) de verdade.
//
// As provas sobem o cliente real (flet 0.86.5, Flutter 3.44.8) num teste de
// widget — sem aparelho e sem compilar nada nativo — com um canal de backend
// gravador: o teste faz o papel do Python, entrega a página ao cliente, manda
// comandos e lê o que o cliente manda de volta.
import 'dart:typed_data';

import 'package:flet/flet.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:msgpack_dart/msgpack_dart.dart' as msgpack;

const idDaView = 20;

// A plataforma é a do celular. Para não travar, a única consulta nativa que
// o cliente faz ao abrir (as informações do aparelho) é respondida em sobe().
const comoAndroid =
    TargetPlatformVariant(<TargetPlatform>{TargetPlatform.android});
const canalDoAparelho =
    MethodChannel('dev.fluttercommunity.plus/device_info');

/// Um teste de widget rodando como num celular Android.
void prova(String descricao, WidgetTesterCallback corpo) {
  testWidgets(descricao, corpo, variant: comoAndroid);
}

/// O canal entre o cliente e o "Python" da prova.
class Gravador implements FletBackendChannel {
  @override
  FletBackendChannelOnPacketCallback onPacket;
  @override
  FletBackendChannelOnDisconnectCallback onDisconnect;
  final List<Message> enviadas = [];

  Gravador({required this.onPacket, required this.onDisconnect});

  /// Manda ao cliente a mesma mensagem que o Python mandaria.
  void manda(Message mensagem) {
    final corpo =
        msgpack.serialize(mensagem.toList(), extEncoder: FletMsgpackEncoder());
    final pacote = Uint8List(1 + corpo.length);
    pacote[0] = 0x00;
    pacote.setRange(1, pacote.length, corpo);
    onPacket(pacote);
  }

  /// O Python mandando a página ao cliente (a tela do app inteira).
  void mandaPagina(Map<String, dynamic> pagina) {
    manda(Message(action: MessageAction.registerClient, payload: {
      'session_id': 'prova',
      'page_patch': pagina,
    }));
  }

  /// O Python chamando um método de um controle (zoom, pan, reset…).
  void mandaComando(int controle, String nome, Map<String, dynamic> args) {
    manda(Message(action: MessageAction.invokeControlMethod, payload: {
      'control_id': controle,
      'call_id': nome,
      'name': nome,
      'args': args,
    }));
  }

  @override
  Future connect() async {}
  @override
  bool get isLocalConnection => true;
  @override
  int get defaultReconnectIntervalMs => 500;
  @override
  void disconnect() {}

  @override
  void send(Uint8List pacote) {
    enviadas.add(Message.fromList(msgpack.deserialize(
        Uint8List.sublistView(pacote, 1),
        extDecoder: FletMsgpackDecoder())));
  }

  /// As respostas do cliente aos comandos: {control_id, call_id, result, error}.
  List<Map> respostas() => [
        for (final m in enviadas)
          if (m.action == MessageAction.invokeControlMethod &&
              m.payload['call_id'] != null)
            m.payload
      ];

  /// Os eventos que o cliente mandou ao Python a respeito de um controle.
  /// (Os da página em si — brilho da tela, tamanho — ficam de fora.)
  List<String> eventos(int controle) => [
        for (final m in enviadas)
          if (m.action == MessageAction.controlEvent &&
              m.payload['target'] == controle)
            m.payload['name'] as String
      ];

  /// Os dados do último evento com este nome, ou null se não chegou.
  Map? dadosDoEvento(int controle, String nome) {
    Map? achado;
    for (final m in enviadas) {
      if (m.action == MessageAction.controlEvent &&
          m.payload['target'] == controle &&
          m.payload['name'] == nome) {
        achado = m.payload['data'] as Map?;
      }
    }
    return achado;
  }
}

/// Sobe o cliente sem página nenhuma e devolve o gravador e a lista de
/// chamadas que o cliente fez ao sistema.
Future<(Gravador, List<String>)> sobeCliente(WidgetTester tester) async {
  final sistema = <String>[];
  tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      canalDoAparelho, (chamada) async => <String, dynamic>{
        // Um celular comum: o cliente só quer saber se é uma TV.
        'board': 'prova',
        'bootloader': 'prova',
        'brand': 'prova',
        'device': 'prova',
        'display': 'prova',
        'fingerprint': 'prova',
        'hardware': 'prova',
        'host': 'prova',
        'id': 'prova',
        'manufacturer': 'prova',
        'model': 'prova',
        'product': 'prova',
        'tags': 'prova',
        'type': 'prova',
        'isPhysicalDevice': false,
        'isLowRamDevice': false,
        'freeDiskSize': 0,
        'totalDiskSize': 0,
        'physicalRamSize': 0,
        'availableRamSize': 0,
        'supported32BitAbis': <String>[],
        'supported64BitAbis': <String>[],
        'supportedAbis': <String>[],
        'systemFeatures': <String>[],
        'version': <String, dynamic>{
          'baseOS': '',
          'codename': 'REL',
          'incremental': '1',
          'previewSdkInt': 0,
          'release': '14',
          'sdkInt': 34,
          'securityPatch': '',
        },
      });
  addTearDown(() => tester.binding.defaultBinaryMessenger
      .setMockMethodCallHandler(canalDoAparelho, null));
  tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform, (chamada) async {
    sistema.add(chamada.method);
    return null;
  });
  addTearDown(() => tester.binding.defaultBinaryMessenger
      .setMockMethodCallHandler(SystemChannels.platform, null));

  Gravador? canal;
  await tester.pumpWidget(FletApp(
    pageUrl: 'mock',
    assetsDir: '',
    channelBuilder: ({
      required onPacket,
      required onDisconnect,
    }) =>
        canal = Gravador(onPacket: onPacket, onDisconnect: onDisconnect),
  ));
  // O cliente pede o canal alguns instantes depois de abrir.
  for (var tentativa = 0; tentativa < 60 && canal == null; tentativa++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
  expect(canal, isNotNull, reason: 'o cliente pediu o canal de backend');
  return (canal!, sistema);
}

/// Deixa a tela assentar: o app aparece no quadro seguinte ao do registro.
Future<void> quadros(WidgetTester tester, [int quantidade = 6]) async {
  for (var quadro = 0; quadro < quantidade; quadro++) {
    await tester.pump(const Duration(milliseconds: 50));
  }
}
