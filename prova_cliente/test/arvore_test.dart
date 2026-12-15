// Prova da árvore genealógica no cliente Flet (Dart) de verdade.
//
// O app desenha a árvore num InteractiveViewer e conta com três coisas para
// encaixar a ave no meio da janela e corrigir o zoom dos botões
// (app/components/genealogy_tree.py):
//   • que o desenho, maior que a janela, NÃO seja espremido nela
//     (constrained false) — senão o que passa da janela é cortado e não há
//     como arrastar até lá;
//   • que o comando pan seja aplicado mesmo chegando junto com a página (o
//     cliente espera o visualizador montar) e que pare na borda do desenho;
//   • que o zoom se afaste a partir do canto do desenho sem mover a janela,
//     e que não desça de um mínimo quando a janela é mais larga que o desenho;
//   • que o passo do pan seja em unidades do desenho (na tela vale a escala):
//     a correção do zoom é dividida por ela no app.
//
// O teste faz o papel do Python: entrega a página com um pedigree de 5
// gerações (desenho de 742 × 1014, ave no meio da altura) numa área de 440 de
// altura, manda os comandos e lê a matriz do visualizador. A largura da
// janela é lida do cliente (o tamanho é avisado pelo evento size_change).
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';

import 'apoio.dart';

const idDoVisor = 50;
const LARGURA = 742.0, ALTURA = 1014.0;   // desenho de 5 gerações
const MARGEM = 60.0;                      // até onde a janela passa da borda
const AVE = Offset(75, 507);              // centro da casa da ave no desenho

/// A tela do app: a área da árvore (440 de altura) com o visualizador dentro.
Map<String, dynamic> pagina({bool constrained = false}) => {
      'theme_mode': 'light',
      'views': [
        {
          '_c': 'View',
          '_i': idDaView,
          'route': '/',
          'controls': [
            {
              '_c': 'Column',
              '_i': 30,
              'controls': [
                {
                  '_c': 'Container',
                  '_i': 40,
                  'height': 440,
                  'content': {
                    '_c': 'InteractiveViewer',
                    '_i': idDoVisor,
                    'constrained': constrained,
                    'min_scale': 0.5,
                    'max_scale': 2.5,
                    'boundary_margin': {
                      'left': 60,
                      'top': 60,
                      'right': 60,
                      'bottom': 60
                    },
                    'on_interaction_start': true,
                    'on_interaction_update': true,
                    'on_size_change': true,
                    'content': {
                      '_c': 'Stack',
                      '_i': 60,
                      'width': 742,
                      'height': 1014,
                      'controls': [
                        // A ave consultada, onde o app a coloca: à esquerda,
                        // no meio da altura.
                        {
                          '_c': 'Container',
                          '_i': 61,
                          'left': 16,
                          'top': 481,
                          'width': 118,
                          'height': 52,
                          'bgcolor': '#6D28D9'
                        },
                        {
                          '_c': 'Container',
                          '_i': 62,
                          'left': 164,
                          'top': 141,
                          'width': 118,
                          'height': 52,
                          'bgcolor': '#2563EB'
                        },
                      ],
                    },
                  },
                },
              ],
            },
          ],
        },
      ],
    };

InteractiveViewer visor(WidgetTester tester) =>
    tester.widget<InteractiveViewer>(find.byType(InteractiveViewer));

/// O tamanho da janela: a área pela qual a árvore é vista.
Size janela(WidgetTester tester) =>
    tester.getSize(find.byType(InteractiveViewer));

/// A caixa do desenho como o visualizador a enxerga — é dela que ele tira os
/// limites do arrasto.
Size desenho(WidgetTester tester) =>
    (tester.renderObject(find.byWidget(visor(tester).child!)) as RenderBox).size;

/// Onde um ponto do desenho aparece na janela.
Offset onde(WidgetTester tester, Offset ponto) => MatrixUtils.transformPoint(
    visor(tester).transformationController!.value, ponto);

/// A escala atual: quanto vale, na janela, 1 px do desenho.
double escala(WidgetTester tester) =>
    (onde(tester, const Offset(100, 0)).dx - onde(tester, Offset.zero).dx) / 100;

/// O app mandando um comando ao visualizador; espera a resposta do cliente.
Future<void> comando(
    Gravador gravador, WidgetTester tester, String nome, Map<String, dynamic> args) async {
  final antes = gravador.respostas().length;
  gravador.mandaComando(idDoVisor, nome, args);
  for (var quadro = 0; quadro < 40 && gravador.respostas().length == antes; quadro++) {
    await tester.pump(const Duration(milliseconds: 50));
  }
  expect(gravador.respostas().length, greaterThan(antes),
      reason: 'o cliente respondeu ao comando $nome');
  expect(gravador.respostas().last['error'], isNull,
      reason: 'comando $nome sem erro');
  await tester.pump();
}

/// Sobe o cliente com a árvore já na tela, sem corte.
Future<Gravador> sobeArvore(WidgetTester tester) async {
  final (gravador, _) = await sobeCliente(tester);
  gravador.mandaPagina(pagina());
  await quadros(tester);
  return gravador;
}

void main() {
  prova('com a configuração padrão, o desenho maior que a janela é espremido nela',
      (tester) async {
    // É o que acontece com o visualizador do jeito que vem: a árvore perde a
    // parte de baixo e não há como arrastar até ela. Por isso o app usa
    // constrained=false.
    final (gravador, _) = await sobeCliente(tester);
    gravador.mandaPagina(pagina(constrained: true));
    await quadros(tester);
    expect(desenho(tester), const Size(LARGURA, 440),
        reason: 'para o visualizador o desenho acaba onde a janela acaba');
    expect(janela(tester).width, closeTo(LARGURA, 0.5),
        reason: 'e a janela mesma encolhe para a largura do desenho');
  });

  prova('com constrained=false o desenho fica inteiro dentro da janela', (tester) async {
    final gravador = await sobeArvore(tester);
    expect(janela(tester).height, 440, reason: 'a janela continua com a altura da área');
    expect(desenho(tester), const Size(LARGURA, ALTURA),
        reason: 'árvore inteira: nada cortado, tudo ao alcance do arrasto');
    expect(gravador.dadosDoEvento(idDoVisor, 'size_change'),
        {'w': janela(tester).width, 'h': janela(tester).height},
        reason: 'o cliente avisa ao app o tamanho real da janela');
  });

  prova('pan chega junto com a página: o cliente espera o visualizador montar e aplica',
      (tester) async {
    final (gravador, _) = await sobeCliente(tester);
    gravador.mandaPagina(pagina());
    // Nenhum quadro no meio: é o que acontece quando o app enquadra a árvore
    // logo depois de mandar a tela.
    await comando(gravador, tester, 'pan', {'dx': 0, 'dy': -287, 'dz': 0});
    await quadros(tester);
    expect(onde(tester, Offset.zero),
        offsetMoreOrLessEquals(const Offset(0, -287), epsilon: 0.01));
    expect(onde(tester, AVE).dy, closeTo(220, 0.5),
        reason: 'a ave consultada fica no meio da janela');
  });

  prova('pan não passa da borda do desenho: para a 60 px dela', (tester) async {
    final gravador = await sobeArvore(tester);
    await comando(gravador, tester, 'pan', {'dx': 0, 'dy': -2000, 'dz': 0});
    expect(onde(tester, Offset.zero).dy, closeTo(440 - ALTURA - MARGEM, 0.5));
    await comando(gravador, tester, 'pan', {'dx': 0, 'dy': 4000, 'dz': 0});
    expect(onde(tester, Offset.zero).dy, closeTo(MARGEM, 0.5));
  });

  prova('zoom se afasta do canto do desenho sem mover a janela; a correção do app devolve o meio',
      (tester) async {
    final gravador = await sobeArvore(tester);
    final meio = janela(tester).width / 2;   // o centro da janela
    await comando(gravador, tester, 'pan', {'dx': 0, 'dy': -287, 'dz': 0});
    await comando(gravador, tester, 'zoom', {'factor': 1.25});
    expect(escala(tester), closeTo(1.25, 0.001));
    expect(onde(tester, Offset.zero),
        offsetMoreOrLessEquals(const Offset(0, -287), epsilon: 0.01),
        reason: 'o zoom em si não arrasta a janela');
    expect(onde(tester, AVE).dy, closeTo(1.25 * 507 - 287, 0.5),
        reason: 'sem correção, a ave desceria na janela');

    // O que o app manda em seguida: andar, ao contrário, o que o meio fugiu.
    // O passo do pan é em unidades do desenho — com 125% vale 25% a mais na
    // tela —, por isso ele é dividido pela escala.
    await comando(gravador, tester, 'pan',
        {'dx': -0.25 * meio / 1.25, 'dy': -0.25 * 507 / 1.25, 'dz': 0});
    expect(onde(tester, Offset(meio, 507)),
        offsetMoreOrLessEquals(Offset(meio, 220), epsilon: 0.5),
        reason: 'o ponto que estava no meio da janela continua no meio');
  });

  prova('reset devolve a janela ao canto do desenho', (tester) async {
    final gravador = await sobeArvore(tester);
    await comando(gravador, tester, 'pan', {'dx': 0, 'dy': -287, 'dz': 0});
    await comando(gravador, tester, 'zoom', {'factor': 1.25});
    await comando(gravador, tester, 'reset', {'animation_duration': null});
    expect(escala(tester), closeTo(1, 0.001));
    expect(onde(tester, Offset.zero),
        offsetMoreOrLessEquals(Offset.zero, epsilon: 0.01),
        reason: 'por isso o app enquadra de novo depois do reset');
  });

  prova('janela mais larga que o desenho: o zoom não desce de um mínimo', (tester) async {
    final gravador = await sobeArvore(tester);
    // 742 de desenho + 60 de cada lado = 862: para cobrir a janela a escala
    // não pode ser menor que largura ÷ 862.
    await comando(gravador, tester, 'zoom', {'factor': 0.8});
    expect(escala(tester), closeTo(janela(tester).width / (LARGURA + 2 * MARGEM), 0.005),
        reason: 'pediu 80%, ficou no mínimo que cobre a janela');
  });

  prova('roda do mouse aproxima em torno do ponteiro e avisa o app', (tester) async {
    final gravador = await sobeArvore(tester);
    final sobre = tester.getCenter(find.byType(InteractiveViewer));
    final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
    await mouse.addPointer(location: sobre);
    await tester.pump();
    // A roda girando para a frente, com o ponteiro sobre a árvore.
    tester.binding.handlePointerEvent(PointerScrollEvent(
      kind: PointerDeviceKind.mouse,
      position: sobre,
      scrollDelta: const Offset(0, -300),
    ));
    await quadros(tester);
    expect(escala(tester), greaterThan(1), reason: 'a roda para a frente aproxima');
    expect(gravador.eventos(idDoVisor), contains('interaction_start'),
        reason: 'o app fica sabendo que o criador mexeu na janela');
  });
}
