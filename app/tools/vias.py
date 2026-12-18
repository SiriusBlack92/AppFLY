# ============================================================
# tools/vias.py — Mapa das vias de ponta a ponta do AppFLY
# ------------------------------------------------------------
# Uma VIA é um caminho completo que o criador percorre no app, do
# primeiro toque ao resultado — incluindo os caminhos de erro. Cada via
# tem um código, o resultado esperado e as etapas nomeadas.
#
# Este arquivo é a fonte única do mapa:
#   • os testes se ligam às vias pelo código (dicionário COBERTURA no
#     topo de cada arquivo de teste);
#   • `python tools/testar_vias.py` confere via a via o que passou, em
#     que etapa caiu e o que ainda não tem teste;
#   • `python tools/testar_vias.py --mapa` gera docs/VIAS-PONTA-A-PONTA.md.
#
# Ao criar uma função nova no app: registre a via aqui (as de erro
# também) e ligue um teste a ela. Via pronta sem teste faz o comando
# sair com erro — nada fica descoberto sem que se saiba.
# ============================================================

PRONTA = "pronta"  # função existe no app
A_CONSTRUIR = "a construir"  # função ainda não foi feita

AREAS = [
    ("E", "Entrada na conta", "Abrir o app, entrar, criar conta, recuperar a senha, sair e excluir a conta."),
    ("S", "Sincronização", "Levar o que foi cadastrado para os outros aparelhos e trazer o que mudou lá."),
    ("P", "Plantel (aves)", "Cadastrar, consultar, editar, dar saída e excluir aves."),
    ("G", "Consulta e genealogia", "Pedigree em tabela, árvore genealógica e PDF."),
    ("R", "Reprodução", "Acasalamentos, linha do tempo, filhotes e ficha para impressão."),
    ("X", "Entrega e operação", "Build, servidor, arranque e o que acontece quando algo dá errado."),
    ("I", "Idioma", "Escolher o idioma pelas bandeiras e ver o app inteiro traduzido."),
]


class Via:
    __slots__ = ("codigo", "nome", "resultado", "etapas", "situacao")

    def __init__(self, codigo, nome, resultado, etapas, situacao=PRONTA):
        self.codigo = codigo
        self.nome = nome
        self.resultado = resultado
        self.etapas = list(etapas)
        self.situacao = situacao

    @property
    def area(self) -> str:
        return self.codigo[0]


_LISTA = [
    # ------------------------------------------------------------
    # E — Entrada na conta
    # ------------------------------------------------------------
    Via(
        "E01",
        "Primeiro uso neste aparelho",
        "Abre na tela de entrada, com o e-mail usado da última vez já preenchido.",
        ["Abre o app", "Não há sessão salva", "Tela de entrada é montada", "E-mail lembrado aparece preenchido"],
    ),
    Via(
        "E02",
        "Entrar com e-mail e senha corretos",
        "O painel abre, a sessão fica salva no aparelho e a sincronização roda sozinha.",
        [
            "Digita e-mail e senha",
            "Toca em Entrar",
            "App pede /auth/login/",
            "Servidor devolve tokens e dados da conta",
            "Sessão é gravada cifrada no aparelho",
            "Painel abre com os totais",
            "Sincronização inicial roda em segundo plano",
        ],
    ),
    Via(
        "E03",
        "Entrar com a senha errada",
        "A mensagem aparece no campo Senha; continua na entrada; nenhuma sessão é criada.",
        [
            "Digita e-mail e senha errada",
            "Toca em Entrar",
            "Servidor responde 401",
            "Erro aparece no campo Senha",
            "Botão volta ao normal",
            "Continua na tela de entrada",
        ],
    ),
    Via(
        "E04",
        "Entrar com e-mail que não tem conta",
        "Mesma mensagem e comportamento do E03 (não revela quais e-mails têm conta).",
        [
            "Digita e-mail sem conta",
            "Toca em Entrar",
            "Servidor responde 401",
            "Mesma mensagem do E03",
            "Continua na tela de entrada",
        ],
    ),
    Via(
        "E05",
        "Entrar sem internet",
        "Aviso “Sem internet” na entrada; o erro do botão diz que os dados continuam no aparelho.",
        [
            "Abre o app sem sinal",
            "Aviso “Sem internet” aparece",
            "Tenta entrar",
            "Falha de rede, não de senha",
            "Nada é gravado",
            "Continua na entrada",
        ],
    ),
    Via(
        "E06",
        "Entrar muitas vezes seguidas (limite de tentativas)",
        "Mensagem “Muitas tentativas…”, com o tempo que falta quando o servidor informa.",
        [
            "Erra a senha 10 vezes",
            "11.ª tentativa recebe 429",
            "Mensagem de aguardar aparece",
            "Nenhuma sessão é criada",
        ],
    ),
    Via(
        "E07",
        "Criar conta com dados válidos",
        "Conta criada no servidor; vai para a verificação de e-mail com o endereço na tela.",
        [
            "Toca em Criar conta",
            "Preenche nome, e-mail, senha e confirmação",
            "Marca o aceite dos Termos de Uso e da Política de Privacidade",
            "Toca em Criar conta",
            "App pede /auth/register/",
            "Servidor devolve tokens",
            "Tela Verificar e-mail mostra o endereço",
        ],
    ),
    Via(
        "E08",
        "Criar conta com e-mail já usado",
        "Erro no campo E-mail (“Já existe uma conta com este e-mail”).",
        [
            "Preenche com e-mail já cadastrado",
            "Toca em Criar conta",
            "Servidor responde 400",
            "Erro aparece no campo E-mail",
            "Continua no cadastro",
        ],
    ),
    Via(
        "E09",
        "Criar conta com dados inválidos",
        "Cada problema é apontado no seu campo; o que o app já detecta não vai ao servidor.",
        [
            "Senhas diferentes → campo de confirmação",
            "Senha curta → campo Senha",
            "Sem aceitar os Termos e a Política → aviso",
            "Senha comum → servidor recusa → campo Senha",
        ],
    ),
    Via(
        "E10",
        "Confirmar o e-mail com o código certo",
        "E-mail marcado como verificado; painel abre sem o aviso de confirmar.",
        [
            "Informa o código de 6 dígitos",
            "App pede /auth/verify-email/",
            "Servidor confirma",
            "Painel abre",
            "Sem aviso de confirmar e-mail",
        ],
    ),
    Via(
        "E11",
        "Verificar e-mail: código errado, reenviar, “Agora não”",
        "Código errado dá erro; reenviar traz código novo (1 por minuto); “Agora não” vai ao painel com aviso.",
        [
            "Código errado → erro no campo",
            "Toca em Reenviar → novo código",
            "Reenviar de novo em menos de 1 minuto → mensagem de aguardar",
            "Toca em Agora não → painel com aviso de confirmar e-mail",
        ],
    ),
    Via(
        "E12",
        "Abrir o app com sessão salva (uso normal)",
        "Painel abre direto, com ou sem internet; nada é pedido.",
        [
            "Abre o app",
            "Há sessão salva",
            "Sessão é carregada sem pedir senha",
            "Painel abre com o plantel",
            "Com internet: sincroniza; sem internet: avisa e segue",
        ],
    ),
    Via(
        "E13",
        "Abrir com bloqueio por digital",
        "Os dados só aparecem depois da digital; “Entrar com a senha” encerra a sessão e vai para a entrada.",
        [
            "Abre o app com bloqueio ligado",
            "Tela de bloqueio, sem dados",
            "Digital recusada → continua bloqueado",
            "Digital certa → painel",
            "“Entrar com a senha” → tela de entrada, sessão encerrada",
        ],
    ),
    Via(
        "E14",
        "Ligar e desligar o bloqueio por digital",
        "A preferência fica no aparelho e vale na próxima abertura.",
        [
            "Abre Conta",
            "Liga “Pedir digital ao abrir”",
            "Fecha o app",
            "Abre de novo",
            "Tela de bloqueio aparece",
            "Desliga em Conta → próxima abertura é direta",
        ],
    ),
    Via(
        "E15",
        "Sessão encerrada pelo servidor",
        "Vai para a entrada com aviso; os dados do aparelho continuam; basta entrar de novo.",
        [
            "Senha redefinida em outro aparelho, conta excluída ou muito tempo sem entrar",
            "App abre com a sessão salva",
            "Sincronização recebe 401 e o refresh é recusado",
            "Sessão é encerrada",
            "Entrada com aviso",
            "Arquivo do plantel preservado",
        ],
    ),
    Via(
        "E16",
        "Access token vence durante o uso",
        "Renova sozinho; o criador não percebe; os tokens novos são gravados.",
        [
            "Token de acesso vence",
            "Pedido recebe 401",
            "App renova com o refresh",
            "Novos tokens são gravados",
            "Pedido é repetido e segue",
        ],
    ),
    Via(
        "E17",
        "Esqueci a senha — caminho completo",
        "Código por e-mail, senha nova definida, entra com a nova; outros aparelhos desconectam.",
        [
            "Toca em Esqueci a senha",
            "Informa o e-mail",
            "App pede /auth/forgot-password/",
            "Código chega por e-mail",
            "Informa código e senha nova",
            "App pede /auth/reset-password/",
            "Volta para a entrada",
            "Entra com a senha nova",
        ],
    ),
    Via(
        "E18",
        "Esqueci a senha — código errado ou e-mail sem conta",
        "Resposta igual com ou sem conta; código errado dá erro e nada muda.",
        ["E-mail sem conta → mesma resposta", "Código errado → erro", "Senha não é alterada", "Pode tentar de novo"],
    ),
    Via(
        "E19",
        "Alterar senha",
        "Senha atual errada é apontada no campo; certa troca a senha: este aparelho continua, os outros desconectam.",
        [
            "Abre Conta → Alterar senha",
            "Senha atual errada → erro no campo",
            "Senha atual certa e senha nova → senha trocada",
            "Este aparelho continua conectado",
            "Outro aparelho com a conta é desconectado",
        ],
    ),
    Via(
        "E20",
        "Perfil do criador",
        "Salva no plantel, sincroniza, atualiza o nome do cabeçalho e a sugestão de anilha.",
        [
            "Abre Conta → Perfil do criador",
            "Preenche nome, canaril, clube, sigla e nº do criador",
            "Salva",
            "Nome do cabeçalho muda",
            "Nova ave já sugere a anilha com a sigla",
            "Chega ao servidor",
        ],
    ),
    Via(
        "E21",
        "Sair sem alterações pendentes",
        "Volta para a entrada; o servidor invalida a sessão; o plantel fica no aparelho.",
        [
            "Abre Conta → Sair",
            "Sem pendências: sai direto",
            "Servidor recebe /auth/logout/",
            "Tela de entrada",
            "Arquivo do plantel preservado",
        ],
    ),
    Via(
        "E22",
        "Sair com alterações ainda sem enviar",
        "O app pergunta: Cancelar fica; Sair mantém as alterações para a próxima entrada; "
        "Sincronizar e sair envia antes.",
        [
            "Fica sem internet",
            "Cadastra uma ave",
            "Abre Conta → Sair",
            "Diálogo com Cancelar / Sincronizar e sair / Sair",
            "Cada escolha leva ao resultado esperado",
        ],
    ),
    Via(
        "E23",
        "Excluir conta e dados (senha certa)",
        "Conta e registros apagados no servidor; dados do aparelho removidos; entrada com aviso.",
        [
            "Abre Conta → Excluir conta e dados",
            "Lê o aviso de que não tem volta",
            "Informa a senha",
            "Confirma",
            "App pede DELETE /auth/account/",
            "Plantel local é apagado",
            "Entrada com aviso",
        ],
    ),
    Via(
        "E24",
        "Excluir conta — senha errada ou em branco",
        "O diálogo só fecha quando a senha é aceita; nada é apagado; depois de 5 erros em 1 minuto, manda aguardar.",
        [
            "Toca em excluir sem senha → campo apontado, diálogo continua",
            "Informa a senha errada",
            "Servidor responde 400",
            "Erro no campo da senha; diálogo volta",
            "Continua logado e com os dados",
            "6.ª tentativa em 1 minuto → 429 → mensagem de aguardar",
        ],
    ),
    Via(
        "E25",
        "Abrir os Termos de Uso, a Política de Privacidade e a Política de Cookies",
        "Os links abrem os três documentos (na entrada, no cadastro e em Conta) no navegador, no idioma do app.",
        [
            "Toca em Termos de Uso e em Política de Privacidade, na entrada",
            "No cadastro, o aceite traz os dois documentos",
            "Navegador abre cada endereço com o idioma do app",
            "Pelo menu Conta: os três documentos",
        ],
    ),
    Via(
        "E26",
        "Dados locais ilegíveis (chave do aparelho trocada, arquivo corrompido)",
        "O arquivo antigo é preservado à parte; o plantel volta do servidor; o app não trava.",
        [
            "Arquivo do plantel fica ilegível",
            "App abre normalmente",
            "Arquivo antigo é guardado com outro nome",
            "Plantel é baixado de novo do servidor",
        ],
    ),
    # ------------------------------------------------------------
    # S — Sincronização
    # ------------------------------------------------------------
    Via(
        "S01",
        "Aparelho novo recebe o plantel inteiro",
        "Depois de entrar, o aparelho tem tudo o que está no servidor.",
        ["Entra na conta", "Fila de envio vazia", "Leitura desde o ponto 0", "Plantel aparece no painel e na lista"],
    ),
    Via(
        "S02",
        "Alteração feita num aparelho aparece no outro",
        "O que mudou lá chega aqui na próxima sincronização.",
        [
            "Outro aparelho altera uma ave",
            "Este aparelho sincroniza",
            "Registro vem na leitura",
            "Lista e ficha mostram o valor novo",
        ],
    ),
    Via(
        "S03",
        "Sem internet: alterações ficam pendentes e enviam depois",
        "Nada se perde; o app mostra quantas alterações aguardam; envia quando o sinal volta.",
        [
            "Fica sem sinal",
            "Cadastra/altera aves",
            "Contador de pendentes aparece",
            "Sinal volta",
            "Envio acontece sozinho",
            "Contador zera",
        ],
    ),
    Via(
        "S04",
        "Mesma ave alterada nos dois aparelhos (conflito)",
        "Prevalece a alteração mais recente; a outra fica guardada em “Alterações substituídas”.",
        [
            "Aparelho A edita sem sinal",
            "Aparelho B edita depois",
            "A volta a sincronizar",
            "Servidor devolve a versão de B",
            "A mostra a versão de B",
            "Versão de A fica guardada",
        ],
    ),
    Via(
        "S05",
        "Alterações substituídas: restaurar ou abandonar",
        "Restaurar reaplica a versão antiga como a mais recente; abandonar a remove da lista.",
        [
            "Abre Conta → Alterações substituídas",
            "Vê o que ficou de fora",
            "Restaurar → volta a ser a vigente e sincroniza",
            "ou Abandonar → some da lista",
        ],
    ),
    Via(
        "S06",
        "Exclusão feita num aparelho some no outro",
        "A ave excluída desaparece em todos; quem ficou muito tempo offline não a ressuscita.",
        [
            "A exclui uma ave já sincronizada",
            "Marca de exclusão vai ao servidor",
            "B sincroniza → ave some",
            "Aparelho que estava offline sincroniza → ave continua excluída",
        ],
    ),
    Via(
        "S07",
        "Relógio do aparelho adiantado",
        "O servidor recusa o horário; o app corrige pelo relógio do servidor e reenvia.",
        [
            "Aparelho com data adiantada",
            "Registro é enviado",
            "Servidor responde clock_ahead",
            "App corrige o relógio e re-carimba",
            "Registro é aceito",
        ],
    ),
    Via(
        "S08",
        "Registro recusado pelo servidor",
        "Sai da fila, aparece em “Registros não aceitos” com o motivo; salvar de novo reenvia.",
        [
            "Registro fora da regra é enviado",
            "Servidor devolve o motivo",
            "Registro sai da fila (não fica tentando)",
            "Aparece em Conta com o motivo",
            "Salvar de novo volta à fila",
            "ou Apagar remove do aparelho",
        ],
    ),
    Via(
        "S09",
        "“Sincronizar agora” (Conta)",
        "Avisa o resultado: tudo sincronizado / erro de rede / sessão encerrada.",
        [
            "Abre Conta → Sincronizar agora",
            "Execução imediata",
            "Sucesso → aviso verde",
            "Sem rede → aviso de erro",
            "Sessão encerrada → vai para a entrada",
        ],
    ),
    Via(
        "S10",
        "Servidor fora do ar ou instável",
        "Nada se perde: a fila continua e o app tenta de novo depois.",
        ["Servidor responde 5xx", "Erro não encerra a sessão", "Fila de envio intacta", "Tentativa posterior funciona"],
    ),
    Via(
        "S11",
        "Voltar para o app sincroniza em seguida",
        "Ao retomar o app, ele confere o servidor.",
        [
            "App fica em segundo plano",
            "Outro aparelho altera algo",
            "Usuário volta ao app",
            "Sincronização dispara",
            "Mudança aparece",
        ],
    ),
    Via(
        "S12",
        "Contas diferentes nunca veem dados uma da outra",
        "Cada conta só lê e grava o próprio plantel, no aparelho e no servidor.",
        [
            "Conta A cadastra aves",
            "Conta B sincroniza",
            "B não recebe nada de A",
            "Arquivos locais são separados por conta",
        ],
    ),
    Via(
        "S13",
        "Edição feita enquanto o envio estava a caminho não se perde",
        "O registro só sai da fila quando o servidor aceitou E ele não mudou de novo.",
        [
            "Envio de uma ave começa",
            "Ave é editada antes da resposta",
            "Resposta chega",
            "Registro continua na fila",
            "A versão mais nova é enviada",
        ],
    ),
    Via(
        "S14",
        "Plantel grande: envio em lotes e recebimento em páginas",
        "Lotes de até 200 no envio; páginas de 500 na leitura; cursor retoma de onde parou.",
        ["505 registros", "Enviados em 3 lotes", "Lidos em 2 páginas", "Cursor no fim"],
    ),
    Via(
        "S15",
        "Menu Conta mostra o que falta resolver",
        "“Alterações substituídas (n)” e “Registros não aceitos (n)” aparecem só quando existem.",
        ["Há versões substituídas", "Menu Conta mostra a entrada com a quantidade", "Resolvidas → entrada some"],
    ),
    # ------------------------------------------------------------
    # P — Plantel (aves)
    # ------------------------------------------------------------
    Via(
        "P01",
        "Painel: totais e seletor de ano",
        "Aves no plantel (total, machos, fêmeas) e filhotes do ano escolhido.",
        [
            "Abre o Painel",
            "Totais do plantel",
            "Filhotes do ano atual",
            "Muda o ano com as setas",
            "Muda o ano pela lista",
            "Filhotes recalculam",
        ],
    ),
    Via(
        "P02",
        "Painel: últimas aves e atalhos",
        "Últimas aves tocáveis; “Nova ave” abre o cadastro; “Ver todas” abre a lista.",
        [
            "Abre o Painel",
            "Últimas aves listadas",
            "Toque numa → ficha",
            "“Nova ave” → cadastro",
            "“Ver todas” → lista",
        ],
    ),
    Via(
        "P03",
        "Lista de aves: busca, filtros e “Mostrar mais”",
        "Busca por anilha, nome ou cor; filtros Todas/Ativas/Inativas/Machos/Fêmeas/Filhotes.",
        [
            "Abre Aves",
            "Todas as aves",
            "Digita na busca",
            "Escolhe um filtro",
            "Plantel grande → mostra 40 e oferece “Mostrar mais”",
        ],
    ),
    Via(
        "P04",
        "Cadastrar ave nova (caminho completo)",
        "Ave salva no aparelho, entra na fila de envio e chega ao servidor.",
        [
            "“Nova ave”",
            "Anilha do ano já é sugerida",
            "Preenche os dados",
            "Salva",
            "Ave aparece na lista e no painel",
            "Fica pendente",
            "É enviada ao servidor",
        ],
    ),
    Via(
        "P05",
        "Validações da ave",
        "Anilha obrigatória e única no ano; ano entre 1900 e 2100; saída não antes do nascimento.",
        [
            "Anilha vazia → campo",
            "Anilha repetida no ano → campo",
            "Ano inválido → campo",
            "Saída antes do nascimento → campo",
        ],
    ),
    Via(
        "P06",
        "Escolher pai e mãe",
        "Só machos para pai e só fêmeas para mãe; a ave não pode ser a própria mãe; sem ciclo.",
        [
            "Abre o cadastro",
            "Toca em Pai → só machos",
            "Toca em Mãe → só fêmeas",
            "Salva",
            "Ficha mostra os pais",
            "Parentesco que fecharia ciclo é recusado",
        ],
    ),
    Via(
        "P07",
        "Editar ave",
        "As alterações são salvas, voltam para a tela de origem e sincronizam.",
        ["Abre a ficha → Editar ave", "Altera um campo", "Salva", "Ficha mostra o valor novo", "Alteração é enviada"],
    ),
    Via(
        "P08",
        "Registrar a saída da ave",
        "Com a saída informada, a ave deixa de contar no plantel e aparece em Inativas.",
        [
            "Edita a ave",
            "Escolhe o tipo de saída e a data",
            "Salva",
            "Total do plantel diminui",
            "Ave aparece em Inativas",
        ],
    ),
    Via(
        "P09",
        "Excluir ave sem vínculos",
        "Pede confirmação, apaga em todos os aparelhos e volta para a tela anterior.",
        ["Abre a ficha → Excluir", "Confirma", "Ave some", "Volta para a tela anterior", "Exclusão é enviada"],
    ),
    Via(
        "P10",
        "Excluir ave com filhos ou acasalamento",
        "Bloqueado, com a orientação de registrar a saída para não perder o pedigree.",
        ["Abre a ficha de uma ave com filhos", "Toca em Excluir", "Diálogo explica o motivo", "Ave continua lá"],
    ),
    Via(
        "P11",
        "Ficha da ave",
        "Dados, origem, situação, pais (tocáveis), filhos, acasalamentos e anotações.",
        [
            "Abre a ficha",
            "Dados e situação",
            "Pais",
            "Filhos",
            "Acasalamentos",
            "Anotações",
            "Toque num parente abre a ficha dele",
        ],
    ),
    Via(
        "P12",
        "Navegação: barra inferior, voltar e empilhamento",
        "As abas trocam de tela; a seta de voltar e o botão Voltar do Android retornam por onde "
        "veio. Do lado do cliente, o comportamento é provado em prova_cliente (Dart).",
        [
            "Barra inferior troca de aba",
            "Lista → ficha → ficha do pai → ficha da avó",
            "Voltar desfaz uma por vez",
            "Na tela de entrada: não há para onde voltar",
            "Criar conta e Recuperar senha: Voltar volta para a entrada",
            "Numa aba: não há para onde voltar; o app segue aberto",
            "Empilhadas: desfaz uma por vez, como a seta",
            "Aba que não abre: fica a atual, e o Voltar continua certo",
            "A tela para onde se volta não abre: fica nesta, avisa e registra o erro",
            "Se nem o aviso sair: o sistema ainda recebe resposta",
            "No bloqueio por digital: o Voltar não pula a digital",
            "Logo depois de criar a conta: Voltar segue para o painel, como “Agora não”",
        ],
    ),
    Via(
        "P13",
        "As telas se atualizam sozinhas",
        "Painel e listas repintam quando um dado muda (edição local ou sincronização).",
        ["Lista aberta", "Dado muda", "Lista atualiza sem reabrir"],
    ),
    # ------------------------------------------------------------
    # G — Consulta e genealogia
    # ------------------------------------------------------------
    Via(
        "G01",
        "Buscar ave e ver o pedigree em tabela",
        "Tabela com a ave, pais, avós, bisavós e tataravós; ancestral tocado abre a ficha.",
        [
            "Abre Consulta",
            "Busca pela anilha",
            "Toca na ave",
            "Tabela do pedigree: 5 gerações",
            "Ancestral tocado abre a ficha",
            "Voltar reencontra o mesmo pedigree",
        ],
    ),
    Via(
        "G02",
        "Alternar para a árvore genealógica",
        "Árvore com a ave à esquerda e uma coluna por geração de ancestrais. Árvore maior "
        "que a tela abre com a ave no meio e arrasta até o fim, sem corte. Pinça (ou roda "
        "do mouse) para zoom; botões − e + mantêm no meio o que estava no meio.",
        [
            "Alterna tabela/árvore",
            "Árvore abre com a ave no meio",
            "Arrasta até o fim",
            "Pinça ou roda do mouse para zoom",
            "Botões − e +",
            "Volta ao tamanho",
            "Casa da árvore abre a ficha",
        ],
    ),
    Via(
        "G03",
        "Ave sem pais conhecidos",
        "As casas vazias aparecem como “não informado”; pai que ainda não chegou de outro "
        "aparelho aparece como “não encontrada no plantel”.",
        [
            "Consulta ave sem filiação",
            "Casas marcadas como não informadas",
            "Pai que não chegou de outro aparelho",
            "A árvore mostra o mesmo",
        ],
    ),
    Via(
        "G04",
        "Gerar PDF do pedigree",
        "PDF com cabeçalho do criador; compartilhar e salvar.",
        [
            "Toca em Gerar PDF",
            "PDF é gerado com o cabeçalho do criador",
            "Compartilhar",
            "ou Salvar no aparelho",
            "Desistir de salvar",
            "Falha ao compartilhar ou salvar",
        ],
    ),
    Via(
        "G05",
        "Abrir a genealogia a partir da ficha",
        "“Ver genealogia” abre já na árvore da ave, com seta para voltar; a tabela do pedigree fica a um toque.",
        [
            "Abre a ficha",
            "Toca em Ver genealogia",
            "A árvore abre com a ave",
            "Tabela do pedigree a um toque",
            "Voltar retorna à ficha",
            "Tocar na aba de novo começa outra consulta",
        ],
    ),
    Via(
        "G06",
        "Consulta sem aves ou com ave inexistente",
        "Explica que não há aves ou que a anilha não foi encontrada.",
        ["Consulta vazia", "Busca por anilha que não existe", "Ave excluída em outro aparelho durante a consulta"],
    ),
    # ------------------------------------------------------------
    # R — Reprodução
    # ------------------------------------------------------------
    Via(
        "R01",
        "Lista de acasalamentos por ano",
        "Acasalamentos do ano escolhido, com gaiola, casal e a última etapa alcançada.",
        [
            "Abre Reprodução: sem acasalamentos, orienta",
            "Cadastro aparece na lista do ano",
            "Do mais recente para o mais antigo",
            "Muda o ano com as setas",
            "Muda o ano pela lista",
        ],
    ),
    Via(
        "R02",
        "Cadastrar acasalamento",
        "Gaiola, macho, fêmea, datas, ovos e filhotes; vai para a lista e para o servidor.",
        [
            "Atalho do Painel → cadastro",
            "Preenche gaiola, macho, fêmea, datas, ovos e filhotes",
            "Salva",
            "Aparece na lista, com a última etapa",
            "Chega ao servidor",
        ],
    ),
    Via(
        "R03",
        "Validações do acasalamento",
        "As listas de macho e de fêmea só oferecem aves do sexo certo; o que falta ou está "
        "fora de ordem é apontado no campo e nada é gravado. Sexo trocado e mesma ave são "
        "recusados pelas regras, mesmo num registro que chegue de outro aparelho.",
        [
            "Sem macho e sem fêmea → erro em cada campo",
            "Datas fora de ordem → erro na etapa",
            "Número inválido → erro",
            "Corrigido: salva",
        ],
    ),
    Via(
        "R04",
        "Detalhe com a linha do tempo",
        "Juntou → postura → choca → nascimento → separação, com as datas e o que ainda não aconteceu.",
        [
            "Abre o acasalamento",
            "Linha do tempo: cada etapa com a sua data",
            "O que ainda não aconteceu fica à parte",
            "Toque no macho abre a ficha; voltar reencontra o acasalamento",
            "Edita as etapas",
            "A alteração chega ao servidor",
        ],
    ),
    Via(
        "R05",
        "Registrar filhotes",
        "Cria aves já ligadas ao pai, à mãe e ao acasalamento, com anilha sugerida.",
        [
            "Abre o acasalamento → Registrar filhotes",
            "Anilhas sugeridas em sequência",
            "Salva o lote",
            "Cada filhote é uma ave do plantel, ligada ao casal",
            "Filhotes aparecem na ficha dos pais",
            "Chega ao servidor já ligado",
        ],
    ),
    Via(
        "R06",
        "Filhote com anilha repetida",
        "O lote inteiro é recusado; nenhum filhote entra pela metade.",
        [
            "Dois filhotes com a mesma anilha",
            "Salva → o erro aponta a linha repetida",
            "Nada é gravado",
            "Anilha que já existe no plantel: o lote também para",
        ],
    ),
    Via(
        "R07",
        "Editar ou excluir acasalamento",
        "Os filhos perdem o vínculo com a gaiola, mas continuam com pai e mãe.",
        [
            "Cancelar não faz nada",
            "Exclui o acasalamento",
            "Filhos mantêm pai e mãe",
            "Também pela edição; e chega ao servidor",
        ],
    ),
    Via(
        "R08",
        "Ficha de anotações em PDF para impressão",
        "Ficha dos acasalamentos do ano, 4 por página, para imprimir; compartilhar e salvar.",
        [
            "Toca em Ficha para impressão: o PDF é gerado",
            "Compartilhar",
            "…ou Salvar no aparelho",
            "Ano sem acasalamento: explica em vez de gerar",
        ],
    ),
    Via(
        "R09",
        "Acasalamentos aparecem na ficha de cada ave",
        "A ficha da ave lista as gaiolas em que ela está, com a parceira e a data.",
        ["Abre a ficha de um reprodutor", "Toque no acasalamento abre o detalhe", "Na ficha da fêmea também"],
    ),
    # ------------------------------------------------------------
    # X — Entrega e operação
    # ------------------------------------------------------------
    Via(
        "X01",
        "Build de validação do APK",
        "APK de teste gerado no ambiente isolado, com manifesto conferido: sem backup, sem "
        "Android TV e com http:// simples liberado só neste tipo de build.",
        [
            "Fontes sincronizadas",
            "Versões Dart travadas",
            "Build",
            "Manifesto conferido: backup, Android TV, http simples",
        ],
    ),
    Via(
        "X02",
        "Servidor: testes e roteiro HTTP",
        "Suíte do servidor passa; roteiro por HTTP real contra o servidor de pé.",
        ["manage.py test", "Servidor sobe em banco temporário", "Roteiro HTTP"],
    ),
    Via(
        "X03",
        "Arranque do app",
        "Sem sessão abre a entrada; com sessão salva abre o painel; nenhuma exceção em thread.",
        ["Arranca sem sessão", "Arranca com sessão"],
    ),
    Via(
        "X04",
        "Erro inesperado fica registrado",
        "O app não fecha; o erro fica registrado com a tela e a ação, sobrevive a reiniciar e Diagnóstico o mostra.",
        [
            "Ação do criador falha",
            "Erro é registrado com tela e ação e por onde passou",
            "Mensagem amigável aparece e o app segue",
            "Tela que não abre: fica a anterior e o erro fica registrado",
            "Diagnóstico lista o erro (na entrada ou em Conta), copia e compartilha o relatório",
            "Erro de uma execução anterior continua lá depois de reiniciar",
        ],
    ),
    # ------------------------------------------------------------
    # I — Idioma
    # ------------------------------------------------------------
    Via(
        "I01",
        "Escolher o idioma na tela de entrada",
        "A bandeira do idioma em uso abre a lista de idiomas; escolher um remonta a entrada no idioma novo, "
        "que fica guardado para as próximas vezes.",
        [
            "Toca na bandeira do idioma em uso",
            "Lista de idiomas é aberta",
            "Escolhe um idioma",
            "A tela de entrada é remontada no idioma novo",
            "O cadastro também vem no idioma novo, com os documentos do site",
            "Fecha e abre o app: continua no idioma escolhido",
            "Volta ao português pelo mesmo caminho",
        ],
    ),
    Via(
        "I02",
        "Escolher o idioma no menu Conta",
        "As bandeiras no menu Conta trocam o idioma na hora: a tela aberta é remontada e o servidor passa a "
        "receber o idioma do app.",
        [
            "Abre o menu Conta",
            "Toca numa bandeira",
            "O menu fecha e a tela aberta é remontada no idioma novo",
            "Os pedidos ao servidor vão com o idioma do app",
            "Volta ao português pelo mesmo caminho",
        ],
    ),
    Via(
        "I03",
        "Textos do app nos cinco idiomas",
        "Toda frase que o app mostra tem tradução em inglês, espanhol, francês, italiano e alemão, com os "
        "mesmos campos.",
        [
            "Frases do app são recolhidas do código",
            "Cada idioma tem todas as frases",
            "Os campos de cada frase coincidem",
        ],
    ),
]

VIAS = {via.codigo: via for via in _LISTA}


def vias_da_area(letra: str) -> list:
    return [via for via in _LISTA if via.area == letra]
