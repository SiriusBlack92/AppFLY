# AppFLY — Controle de Plantel

App de celular (Android) para controle de plantel/canaril: cadastro de aves,
pedigree, árvore genealógica, acasalamentos com linha do tempo, registro de
filhotes, pedigree e ficha de anotações em PDF. Feito em Python com Flet 0.86,
no mesmo visual e funcionamento do PlusApp.

Os dados ficam no aparelho (cifrados) e sincronizam com a Plataforma Web/API em
`../PlataformaFLY/backend`, que guarda apenas a conta e os dados de cada criador.

## O que o criador faz no app

- **Painel** — aves no plantel e filhotes do ano (total, machos, fêmeas), com
  seletor de ano; atalhos para nova ave e novo acasalamento; últimas aves.
- **Aves** — busca por anilha, nome ou cor; filtros; cadastro e edição em
  formulário; ficha com pais, filhos, acasalamentos e “Ver genealogia” (abre
  direto na árvore da ave).
- **Reprodução** — acasalamentos por ano; cadastro com as datas da gaiola
  (juntou, postura, choca, nascimento, separação); detalhe com a linha do tempo;
  registro de filhotes já ligados ao pai, à mãe e à gaiola; ficha de anotações
  em PDF para imprimir e levar para o criadouro.
- **Consulta** — pedigree de 5 gerações em tabela, árvore genealógica sem corte
  (abre com a ave no meio, com arrastar, pinça ou roda do mouse e botões de
  zoom) e PDF do pedigree para compartilhar ou salvar.
- **Conta** — perfil do criador, sincronização, senha, Termos de Uso, Política de
  Privacidade e Política de Cookies, exclusão da conta e saída.
- **Idioma** — a bandeira do idioma em uso fica no canto da tela de entrada; um
  toque abre a lista (português, inglês, espanhol, francês, italiano e alemão) e
  o app inteiro muda na hora. No menu Conta, as seis bandeiras ficam lado a
  lado. A escolha fica guardada no aparelho, o servidor passa a responder no
  mesmo idioma e os documentos do site (Termos, Privacidade, Cookies) abrem nele.

## Usar o app

Os dados do plantel ficam em dois lugares: no aparelho (cifrados) e no servidor,
que roda no seu computador e guarda o banco `PlataformaFLY/backend/db.sqlite3`. É esse
arquivo que você deve copiar quando quiser fazer backup.

### No computador

Dê dois cliques em `iniciar_app.bat`. Ele sobe o servidor numa janela própria
(se ainda não estiver rodando) e abre o app no navegador. Para encerrar, feche a
janela do app (AppFLY) e a do servidor (Ctrl+C). No computador, a cópia cifrada
dos dados fica em `app\data`.

Na primeira vez que o app abre no navegador, ele baixa da internet o motor de
desenho da página (o app e os seus dados continuam só neste computador e no
servidor). O que o app escreve durante o uso fica guardado em
`..\.build\logs\app.log`, para consultar se algo der errado.

### No celular, pela rede Wi-Fi

O servidor roda no computador e o celular fala com ele pela mesma rede.

1. No computador, dê dois cliques em `..\PlataformaFLY\iniciar_plataforma.bat` (ou `..\PlataformaFLY\backend\iniciar_servidor.bat`).
   A janela mostra o endereço do computador na rede, por exemplo
   `http://192.168.15.8:8000`.
2. Gere o APK de teste uma vez, apontando para esse endereço:

   ```powershell
   .venv\Scripts\python.exe app\tools\build_release.py --dev --servidor 192.168.15.8
   ```

   O arquivo é `appfly-0.1.0-dev-rede.apk`, na raiz desta pasta. Copie para o celular e
   abra; o Android vai pedir permissão para instalar apps de fontes desconhecidas.
3. Na primeira vez, o Windows pode perguntar se o Python pode se comunicar na
   rede: permita (redes particulares). Sem isso o celular não alcança o servidor.

Se o endereço do computador mudar (a janela do servidor mostra o atual), gere o
APK de novo com o endereço novo.

Na primeira vez, crie a conta dentro do app. O código de verificação aparece na
janela do servidor: no uso local nada é enviado por e-mail.

Com o servidor parado, o app continua funcionando com os dados que já estão no
aparelho; a sincronização continua de onde parou quando ele volta.

### Rodar em desenvolvimento (sem os atalhos)

```powershell
cd ..\PlataformaFLY\backend
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000

cd ..\..\AppFLY\app
..\.venv\Scripts\python.exe main.py       # abre o navegador em :8550
```

Em modo desktop a biometria e o compartilhamento nativo de arquivo não existem;
eles só aparecem no aparelho.

### Do zero (criar os ambientes outra vez)

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install flet==0.86.5 requests==2.34.2 Pillow==12.2.0 cryptography==48.0.0 fpdf2==2.9.0 pyflakes ./app/vendor
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
```

O servidor e a plataforma web têm o próprio passo a passo e Docker em `../PlataformaFLY`.

## Testes

Na raiz do projeto:

```powershell
.venv/Scripts/python.exe app/tools/run_tests.py                  # todos os testes + relatório via a via
.venv/Scripts/python.exe app/tools/run_tests.py --servidor       # inclui a suíte e o roteiro do servidor
.venv/Scripts/python.exe app/tools/run_tests.py --build          # inclui o build do APK de teste (demora)
.venv/Scripts/python.exe app/tools/run_tests.py --mapa           # só gera docs/VIAS-PONTA-A-PONTA.md
.venv/Scripts/python.exe app/tools/checa_flet_api.py             # AST x API real do Flet
ruff check app                                                    # análise estática (configuração em ruff.toml)
ruff format --check app                                           # formatação
.venv/Scripts/python.exe prova_cliente\rodar.py                 # botão Voltar e árvore no cliente Flutter real (Dart)
```

No `--build`, a variável de ambiente `APPFLY_SERVIDOR` faz o APK de teste sair
apontando para o servidor da rede (por exemplo `192.168.15.8`).

Os testes usam diretórios próprios e bloqueiam qualquer requisição real.
Rode o `checa_flet_api`, os dois comandos do `ruff` e a `prova_cliente` depois de
qualquer mudança: um parâmetro inválido do Flet só estoura quando a tela é montada
no aparelho, e o `ruff` deve passar sem apontar nada.

### Vias de ponta a ponta

Tudo o que o criador consegue fazer no app está registrado em `app/tools/vias.py`:
uma via é um caminho completo, do primeiro toque ao resultado, com o resultado esperado
e as etapas nomeadas — incluindo os caminhos de erro (senha errada, sem internet,
servidor fora, sessão encerrada). `docs/VIAS-PONTA-A-PONTA.md` é gerado desse arquivo;
não edite à mão.

`run_tests.py` confere via a via e responde:

| Rótulo | Significado |
|---|---|
| `PASSOU` | todos os testes ligados à via passaram |
| `FALHOU` | caiu: mostra o teste, a via, a etapa, o que era esperado, o que saiu e a linha |
| `SEM TESTE` | a via existe no app, mas nenhum teste está ligado a ela |
| `PULADO` | o teste existe, mas não rodou nesta máquina (falta o ambiente do servidor) |
| `A CONSTRUIR` | a função ainda não foi feita |
| `SOB DEMANDA` | roda com `--build` ou `--servidor` |

Via pronta sem teste conta como falha: o comando sai com erro e nada fica descoberto
em silêncio. Uma queda que linha nenhuma do mapa cobre — teste sem via ligada, ou
arquivo de teste que caiu fora de um bloco — aparece na seção **Quedas fora do mapa**
e também derruba o resultado. Ao criar uma função nova, registre a via em
`tools/vias.py` e ligue um teste a ela pelo dicionário `COBERTURA`, no topo do
arquivo de teste.

### Como são os testes de ponta a ponta

`tests/_app_e2e.py` sobe o `main()` de verdade — navegação, telas, sincronização em
segundo plano e armazenamento cifrado são os de produção — e dirige o app como o
criador: entra, digita, toca, responde diálogos e espera a tela seguinte. A rede vai
para `tests/_servidor_falso.py`, que responde com o mesmo contrato do servidor real
(contas, códigos, tokens com rotação, limites de uso, sincronização) e simula o que
não se controla: servidor fora do ar, instável, token vencido e alterações feitas em
outro aparelho. Os arquivos `test_vias_entrada.py`, `test_vias_plantel.py`,
`test_vias_consulta.py` e `test_vias_reproducao.py` percorrem as vias por esse
caminho; `test_idioma.py` percorre a escolha do idioma pelas bandeiras (e confere
que toda frase do app tem tradução nos cinco idiomas); os demais testes cobrem
cada peça isolada.

Os testes dirigem controles e conferem o que o app entrega ao sistema — por exemplo,
os bytes do PDF passados à folha de compartilhamento e à tela de salvar.

Duas partes que dependem do lado Dart do Flet têm prova própria em `prova_cliente/`
(14 testes de widget em Dart sobem o cliente real, sem aparelho): o **botão Voltar**
do Android (o que o app responde é coberto pelas vias; o que o cliente Flet faz com a
mensagem `popRoute` é provado em `voltar_test.dart`) e a **árvore genealógica**
(`arvore_test.dart`: desenho inteiro sem corte, enquadramento na ave, limite da borda,
zoom dos botões, tamanho real, zoom mínimo e roda do mouse).

O que é do aparelho mesmo só se confirma no aparelho: arrastar e pinçar a árvore no
toque, a folha de compartilhar, a tela “salvar como” e o desbloqueio por digital.

### Quando algo dá errado no aparelho

O app anota a tela aberta e a ação do criador a cada momento. Um erro que não era
para acontecer fica registrado com a tela, a ação, o erro e por onde ele passou — e
sobrevive a reiniciar o app. O criador vê no diálogo **Conta → Diagnóstico** (no
formato do PlusApp; ou no link “Diagnóstico” da tela de entrada, para erros antes de
entrar) e pode copiar ou compartilhar o relatório com o suporte. O relatório não traz
senha nem dados do plantel.

## Build Android

```powershell
.venv\Scripts\python.exe app\tools\build_release.py --dev                          # APK de teste para este computador (127.0.0.1)
.venv\Scripts\python.exe app\tools\build_release.py --dev --servidor 192.168.15.8  # APK de teste para o servidor da rede Wi-Fi
.venv\Scripts\python.exe app\tools\build_release.py 1.0.0 apk                      # APK release
.venv\Scripts\python.exe app\tools\build_release.py 1.0.0 aab                      # AAB para a Play Store
```

- A versão vem de `APP_VERSION` em `app/config.py`.
- Tudo fica dentro de `F:\SistemFly`: fontes em `.build/appfly`, caches em
  `.build/caches`, temporários em `.build/tmp`, logs em `.build/logs`.
- **APK de teste** (`--dev`): assinatura de depuração, aceita `http://` simples e
  não é para publicar. São dois arquivos, para não um escrever por cima do outro:
  `appfly-<versão>-dev.apk` (servidor deste computador) e
  `appfly-<versão>-dev-rede.apk` (servidor da rede Wi-Fi — o que vai para o celular).
- **Build de loja**: exige keystore e senha em `F:\SistemFly\keystores`; o AAB
  também exige `release.json` na raiz com `API_BASE_URL`, `PRIVACY_URL` e
  `ACCOUNT_DELETION_URL` (todos `https://`). Não aceita `http://`.
- O build confere o manifesto final antes de entregar: sem backup dos dados, sem
  Android TV, sem permissões além das previstas e `http://` só no APK de teste.
- O build não publica nada.
- As ferramentas são lidas de onde já estão nesta máquina (Flutter em `C:\src`,
  Android SDK e JDK na pasta do usuário) e nunca são alteradas. Para apontar para
  outro lugar, defina `APPFLY_FLUTTER_SDK`, `APPFLY_ANDROID_SDK` ou `APPFLY_JDK`.

## Estrutura

```
AppFLY/
├── iniciar_app.bat, iniciar_app.py   # dois cliques: sobe o servidor e abre o app
├── prova_cliente/                    # provas no cliente Flutter real (Dart): botão Voltar e árvore
├── docs/                             # mapa de vias (gerado por testar_vias.py --mapa)
└── app/
    ├── main.py      # entrada: só compõe as partes do fluxo e dá o arranque
    ├── fluxo/       # o que era tudo dentro do main(): conta, navegação, telas,
    │                # sincronização, escritas do plantel e sair — cada um monta
    │                # suas funções sobre o mesmo estado (`ctx`)
    ├── config.py    # versão, URLs, paleta do app (preto, branco e cinza), rótulos do domínio
    ├── components/
    │   ├── shell.py             # cabeçalho padrão, barra inferior e diálogo Conta
    │   ├── form.py              # botões, cartões de formulário, rodar ação em thread
    │   ├── pickers.py           # campo de data, campo de ave e lista de anos
    │   ├── bird_card.py         # card da ave (lista, painel)
    │   ├── mating_card.py       # card do acasalamento (reprodução)
    │   ├── genealogy_tree.py    # árvore genealógica com arrastar e zoom
    │   ├── exportacao.py        # diálogo Compartilhar / Salvar de um PDF
    │   ├── diagnostics_dialog.py# diálogo Diagnóstico
    │   ├── idioma.py            # escolha do idioma pelas bandeiras (entrada e menu Conta)
    │   └── loading.py, flet_compat.py
    ├── screens/     # entrada, conta, painel, aves (lista, cadastro, ficha),
    │                # reprodução (lista, cadastro, detalhe, filhotes) e consulta
    ├── services/
    │   ├── plantel_store.py     # banco local cifrado (aves, acasalamentos, preferências)
    │   ├── domain.py            # validações, totais, etapa do acasalamento, sugestão de anilha
    │   ├── pedigree.py          # linhas do pedigree e posições da árvore
    │   ├── pedigree_pdf.py      # PDF do pedigree;  reproducao_pdf.py: ficha de anotações
    │   ├── sync.py, sync_worker.py, api_client.py   # sincronização e HTTP
    │   ├── i18n.py, idiomas/     # idioma em vigor, t() e formato de data; os textos de cada idioma
    │   ├── storage.py, crypto.py, device_key.py, protected_files.py, session_scope.py, data_paths.py
    │   ├── ui.py, app_state.py, biometria.py, diagnostico.py
    ├── vendor/      # extensão própria appfly-local-auth (cofre de chaves + digital)
    ├── tools/       # build, mapa de vias, testes por via, checagem de API
    ├── assets/      # marca NinhoTech: icon.png (launcher), simbolo.webp (login), splash.png e splash_dark.png
    │                # e bandeiras/ (as seis bandeiras do seletor de idioma)
    └── tests/
```

## Regras do projeto

1. Offline-first: falta de conexão nunca trava o trabalho no canaril.
2. A conta e os dados de cada criador são isolados por conta no aparelho.
3. Comunicação e documentação em português do Brasil.
4. Código em português também (o domínio é do criador: `ave`, `acasalamento`,
   `salvar_ave`), com nomes da paleta na família `COLOR_*`. O `main.py` não guarda
   lógica: uma função nova do fluxo vai para o módulo de `fluxo/` que cuida daquele
   assunto; o estado compartilhado entre eles é o `ctx`.
5. Erro que o app engole de propósito diz isso num comentário; os demais são
   registrados no Diagnóstico (`services/diagnostico.py`).
6. Todo texto que o criador lê passa por `t("…")`, escrito em português — a frase é
   a própria chave, e as tabelas de rótulos são `Rotulos({...})`. Os outros idiomas
   ficam em `services/idiomas/<codigo>.py`, um registro por linha: uma frase nova
   entra com a tradução nos cinco arquivos, e `tests/test_idioma.py` falha se
   alguma frase do app faltar ou sobrar em algum deles. Valor que o servidor grava
   (código de sexo, tipo de saída, "Bearer") não é traduzido na origem.
