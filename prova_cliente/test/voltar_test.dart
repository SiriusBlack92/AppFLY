// Prova do botão Voltar do Android no cliente Flet (Dart) de verdade.
//
// O Android entrega o botão Voltar ao Flutter pelo canal de navegação
// (mensagem popRoute). Daqui em diante o caminho é o mesmo em qualquer
// plataforma: WidgetsBinding.handlePopRoute → Router → SimpleRouterDelegate
// (do Flet) → Navigator.maybePop → PopScope da view.
//
// O FletApp sobe com um canal de backend gravador (apoio.dart): o teste faz
// o papel do Python — manda a página ao cliente e anota o que ele manda de volta.
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'apoio.dart';

/// Sobe o cliente com uma tela só (como o AppFLY) e devolve o gravador e a
/// lista de chamadas que o cliente fez ao sistema.
Future<(Gravador, List<String>)> sobe(WidgetTester tester,
    {required bool podeSairDireto, required bool avisaOApp}) async {
  final (gravador, sistema) = await sobeCliente(tester);

  // O app acabou de abrir: o Python manda a página com a view raiz.
  gravador.mandaPagina({
    'theme_mode': 'light',
    'views': [
      {
        '_c': 'View',
        '_i': idDaView,
        'route': '/',
        'controls': [
          {'_c': 'Text', '_i': 3, 'text': 'Prova'}
        ],
        if (!podeSairDireto) 'can_pop': false,
        if (avisaOApp) 'on_confirm_pop': true,
      }
    ],
  });
  await quadros(tester);
  // A view do app está montada na árvore de controles do Flet.
  expect(find.byWidgetPredicate((w) => w is PopScope, skipOffstage: false),
      findsWidgets, reason: 'a view raiz do app está montada');
  return (gravador, sistema);
}

/// O app respondendo ao Voltar: o que View.confirm_pop() envia.
void responde(Gravador gravador, {required bool podeSair}) {
  gravador.mandaComando(idDaView, 'confirm_pop', {'should_pop': podeSair});
}

/// Quantas vezes o cliente pediu ao sistema para tirar o app de cena.
int saiu(List<String> sistema) =>
    sistema.where((chamada) => chamada == 'SystemNavigator.pop').length;

/// O botão Voltar do Android chegando ao Flutter.
Future<void> voltarDoSistema(WidgetTester tester) async {
  await tester.binding.defaultBinaryMessenger.handlePlatformMessage(
      'flutter/navigation',
      // O canal de navegação do Flutter fala JSON.
      const JSONMethodCodec().encodeMethodCall(const MethodCall('popRoute')),
      (_) {});
  await tester.pump();
  await tester.pump();
}

void main() {
  prova('app de tela única, sem intervenção: o Voltar do sistema fecha o app',
      (tester) async {
    final (gravador, sistema) =
        await sobe(tester, podeSairDireto: true, avisaOApp: false);
    await voltarDoSistema(tester);
    expect(sistema, contains('SystemNavigator.pop'),
        reason: 'o sistema é chamado para tirar o app de cena');
    expect(gravador.eventos(idDaView), isEmpty, reason: 'o app nem fica sabendo');
  });

  prova('com can_pop=false e manipulador: o cliente pergunta ao app antes de agir',
      (tester) async {
    final (gravador, sistema) =
        await sobe(tester, podeSairDireto: false, avisaOApp: true);
    await voltarDoSistema(tester);
    expect(gravador.eventos(idDaView), ['confirm_pop'],
        reason: 'o app é avisado do Voltar, na view raiz');
    expect(sistema, isNot(contains('SystemNavigator.pop')),
        reason: 'nada acontece enquanto o app não responde');
    // O app de verdade sempre responde; a espera do cliente tem um tempo
    // limite, que só termina quando a resposta chega.
    responde(gravador, podeSair: false);
    await tester.pump();
    expect(sistema, isNot(contains('SystemNavigator.pop')));
  });

  prova('app responde "eu tratei": o app segue aberto',
      (tester) async {
    final (gravador, sistema) =
        await sobe(tester, podeSairDireto: false, avisaOApp: true);
    await voltarDoSistema(tester);
    responde(gravador, podeSair: false);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(sistema, isNot(contains('SystemNavigator.pop')),
        reason: 'o criador continua no app');
    expect(gravador.eventos(idDaView), ['confirm_pop'],
        reason: 'a tela do app continua montada');
  });

  prova('app responde "pode sair": o cliente deixa o sistema agir',
      (tester) async {
    final (gravador, sistema) =
        await sobe(tester, podeSairDireto: false, avisaOApp: true);
    await voltarDoSistema(tester);
    responde(gravador, podeSair: true);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(sistema, contains('SystemNavigator.pop'),
        reason: 'só agora o sistema é chamado');
  });

  prova('dois toques em Voltar: dois avisos, e uma resposta resolve o que está aberto',
      (tester) async {
    final (gravador, sistema) =
        await sobe(tester, podeSairDireto: false, avisaOApp: true);
    await voltarDoSistema(tester);
    await voltarDoSistema(tester);
    expect(gravador.eventos(idDaView).length, 2, reason: 'cada toque vira um aviso');
    expect(saiu(sistema), 0);
    responde(gravador, podeSair: true);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(saiu(sistema), 1,
        reason: 'a resposta resolve o pedido aberto — e só uma vez');
    // Uma resposta repetida (toque já cancelado) não faz o app sair de novo.
    responde(gravador, podeSair: true);
    await tester.pump();
    expect(saiu(sistema), 1);
  });

  prova('can_pop=false sem manipulador: o Voltar não faz nada (por isso os dois vão juntos)',
      (tester) async {
    final (gravador, sistema) =
        await sobe(tester, podeSairDireto: false, avisaOApp: false);
    await voltarDoSistema(tester);
    expect(sistema, isNot(contains('SystemNavigator.pop')));
    expect(gravador.eventos(idDaView), isEmpty);
  });
}
