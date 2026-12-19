# AppFLY — vias de ponta a ponta

Cada via é um caminho completo que o criador percorre no app, do primeiro toque ao resultado — incluindo os caminhos de erro. Este documento é gerado de `app/tools/vias.py` (`python app/tools/testar_vias.py --mapa`); não edite à mão.

Para saber onde algo caiu: `python app/tools/testar_vias.py` mostra via a via o que passou e, quando cai, a etapa, o esperado e o obtido.

## E · Entrada na conta

Abrir o app, entrar, criar conta, recuperar a senha, sair e excluir a conta.

### E01 · Primeiro uso neste aparelho

**Resultado esperado:** Abre na tela de entrada, com o e-mail usado da última vez já preenchido.

1. Abre o app
2. Não há sessão salva
3. Tela de entrada é montada
4. E-mail lembrado aparece preenchido

**Testes:** `test_smoke_boot.py::test_arranque_sem_sessao`, `test_vias_entrada.py::test_entrada_recusada`

### E02 · Entrar com e-mail e senha corretos

**Resultado esperado:** O painel abre, a sessão fica salva no aparelho e a sincronização roda sozinha.

1. Digita e-mail e senha
2. Toca em Entrar
3. App pede /auth/login/
4. Servidor devolve tokens e dados da conta
5. Sessão é gravada cifrada no aparelho
6. Painel abre com os totais
7. Sincronização inicial roda em segundo plano

**Testes:** `test_api_client.py::test_login_ok_e_recusado`, `test_vias_entrada.py::test_entrar_e_reabrir`

### E03 · Entrar com a senha errada

**Resultado esperado:** A mensagem aparece no campo Senha; continua na entrada; nenhuma sessão é criada.

1. Digita e-mail e senha errada
2. Toca em Entrar
3. Servidor responde 401
4. Erro aparece no campo Senha
5. Botão volta ao normal
6. Continua na tela de entrada

**Testes:** `test_api_client.py::test_login_ok_e_recusado`, `test_vias_entrada.py::test_entrada_recusada`

### E04 · Entrar com e-mail que não tem conta

**Resultado esperado:** Mesma mensagem e comportamento do E03 (não revela quais e-mails têm conta).

1. Digita e-mail sem conta
2. Toca em Entrar
3. Servidor responde 401
4. Mesma mensagem do E03
5. Continua na tela de entrada

**Testes:** `test_api_client.py::test_login_ok_e_recusado`, `test_vias_entrada.py::test_entrada_recusada`

### E05 · Entrar sem internet

**Resultado esperado:** Aviso “Sem internet” na entrada; o erro do botão diz que os dados continuam no aparelho.

1. Abre o app sem sinal
2. Aviso “Sem internet” aparece
3. Tenta entrar
4. Falha de rede, não de senha
5. Nada é gravado
6. Continua na entrada

**Testes:** `test_api_client.py::test_falta_de_rede_na_renovacao_nao_encerra_a_sessao`, `test_api_client.py::test_verificacao_de_conectividade`, `test_vias_entrada.py::test_entrar_sem_internet`

### E06 · Entrar muitas vezes seguidas (limite de tentativas)

**Resultado esperado:** Mensagem “Muitas tentativas…”, com o tempo que falta quando o servidor informa.

1. Erra a senha 10 vezes
2. 11.ª tentativa recebe 429
3. Mensagem de aguardar aparece
4. Nenhuma sessão é criada

**Testes:** `test_api_client.py::test_erros_por_campo_e_limite`, `test_vias_entrada.py::test_limite_de_tentativas`

### E07 · Criar conta com dados válidos

**Resultado esperado:** Conta criada no servidor; vai para a verificação de e-mail com o endereço na tela.

1. Toca em Criar conta
2. Preenche nome, e-mail, senha e confirmação
3. Marca o aceite dos Termos de Uso e da Política de Privacidade
4. Toca em Criar conta
5. App pede /auth/register/
6. Servidor devolve tokens
7. Tela Verificar e-mail mostra o endereço

**Testes:** `test_vias_entrada.py::test_criar_conta`

### E08 · Criar conta com e-mail já usado

**Resultado esperado:** Erro no campo E-mail (“Já existe uma conta com este e-mail”).

1. Preenche com e-mail já cadastrado
2. Toca em Criar conta
3. Servidor responde 400
4. Erro aparece no campo E-mail
5. Continua no cadastro

**Testes:** `test_api_client.py::test_erros_por_campo_e_limite`, `test_vias_entrada.py::test_criar_conta`

### E09 · Criar conta com dados inválidos

**Resultado esperado:** Cada problema é apontado no seu campo; o que o app já detecta não vai ao servidor.

1. Senhas diferentes → campo de confirmação
2. Senha curta → campo Senha
3. Sem aceitar os Termos e a Política → aviso
4. Senha comum → servidor recusa → campo Senha

**Testes:** `test_vias_entrada.py::test_criar_conta`

### E10 · Confirmar o e-mail com o código certo

**Resultado esperado:** E-mail marcado como verificado; painel abre sem o aviso de confirmar.

1. Informa o código de 6 dígitos
2. App pede /auth/verify-email/
3. Servidor confirma
4. Painel abre
5. Sem aviso de confirmar e-mail

**Testes:** `test_api_client.py::test_dados_da_conta_e_sync`, `test_vias_entrada.py::test_verificar_email`

### E11 · Verificar e-mail: código errado, reenviar, “Agora não”

**Resultado esperado:** Código errado dá erro; reenviar traz código novo (1 por minuto); “Agora não” vai ao painel com aviso.

1. Código errado → erro no campo
2. Toca em Reenviar → novo código
3. Reenviar de novo em menos de 1 minuto → mensagem de aguardar
4. Toca em Agora não → painel com aviso de confirmar e-mail

**Testes:** `test_api_client.py::test_dados_da_conta_e_sync`, `test_vias_entrada.py::test_verificar_email`

### E12 · Abrir o app com sessão salva (uso normal)

**Resultado esperado:** Painel abre direto, com ou sem internet; nada é pedido.

1. Abre o app
2. Há sessão salva
3. Sessão é carregada sem pedir senha
4. Painel abre com o plantel
5. Com internet: sincroniza; sem internet: avisa e segue

**Testes:** `test_smoke_boot.py::test_arranque_com_sessao`, `test_store.py::test_grava_e_le_cifrado`, `test_vias_entrada.py::test_entrar_e_reabrir`

### E13 · Abrir com bloqueio por digital

**Resultado esperado:** Os dados só aparecem depois da digital; “Entrar com a senha” encerra a sessão e vai para a entrada.

1. Abre o app com bloqueio ligado
2. Tela de bloqueio, sem dados
3. Digital recusada → continua bloqueado
4. Digital certa → painel
5. “Entrar com a senha” → tela de entrada, sessão encerrada

**Testes:** `test_vias_entrada.py::test_bloqueio_por_digital`

### E14 · Ligar e desligar o bloqueio por digital

**Resultado esperado:** A preferência fica no aparelho e vale na próxima abertura.

1. Abre Conta
2. Liga “Pedir digital ao abrir”
3. Fecha o app
4. Abre de novo
5. Tela de bloqueio aparece
6. Desliga em Conta → próxima abertura é direta

**Testes:** `test_vias_entrada.py::test_bloqueio_por_digital`

### E15 · Sessão encerrada pelo servidor

**Resultado esperado:** Vai para a entrada com aviso; os dados do aparelho continuam; basta entrar de novo.

1. Senha redefinida em outro aparelho, conta excluída ou muito tempo sem entrar
2. App abre com a sessão salva
3. Sincronização recebe 401 e o refresh é recusado
4. Sessão é encerrada
5. Entrada com aviso
6. Arquivo do plantel preservado

**Testes:** `test_api_client.py::test_refresh_recusado_encerra_a_sessao`, `test_sync.py::test_sessao_encerrada_e_repassada`, `test_sync_integracao.py::test_renovacao_de_token`, `test_sync_integracao.py::test_conta_excluida_encerra_a_sessao`, `test_vias_entrada.py::test_sessao_encerrada`, `test_worker.py::test_sessao_encerrada_chega_ao_app`

### E16 · Access token vence durante o uso

**Resultado esperado:** Renova sozinho; o criador não percebe; os tokens novos são gravados.

1. Token de acesso vence
2. Pedido recebe 401
3. App renova com o refresh
4. Novos tokens são gravados
5. Pedido é repetido e segue

**Testes:** `test_api_client.py::test_renova_no_401_e_entrega_os_tokens_novos`, `test_api_client.py::test_falta_de_rede_na_renovacao_nao_encerra_a_sessao`, `test_api_client.py::test_renovacao_concorrente_faz_uma_so_requisicao`, `test_sync_integracao.py::test_renovacao_de_token`, `test_vias_entrada.py::test_token_vence`

### E17 · Esqueci a senha — caminho completo

**Resultado esperado:** Código por e-mail, senha nova definida, entra com a nova; outros aparelhos desconectam.

1. Toca em Esqueci a senha
2. Informa o e-mail
3. App pede /auth/forgot-password/
4. Código chega por e-mail
5. Informa código e senha nova
6. App pede /auth/reset-password/
7. Volta para a entrada
8. Entra com a senha nova

**Testes:** `test_api_client.py::test_dados_da_conta_e_sync`, `test_vias_entrada.py::test_recuperar_senha`

### E18 · Esqueci a senha — código errado ou e-mail sem conta

**Resultado esperado:** Resposta igual com ou sem conta; código errado dá erro e nada muda.

1. E-mail sem conta → mesma resposta
2. Código errado → erro
3. Senha não é alterada
4. Pode tentar de novo

**Testes:** `test_api_client.py::test_sem_rede_e_limite_de_tentativas`, `test_vias_entrada.py::test_recuperar_senha`

### E19 · Alterar senha

**Resultado esperado:** Senha atual errada é apontada no campo; certa troca a senha: este aparelho continua, os outros desconectam.

1. Abre Conta → Alterar senha
2. Senha atual errada → erro no campo
3. Senha atual certa e senha nova → senha trocada
4. Este aparelho continua conectado
5. Outro aparelho com a conta é desconectado

**Testes:** `test_api_client.py::test_dados_da_conta_e_sync`, `test_vias_entrada.py::test_alterar_senha`

### E20 · Perfil do criador

**Resultado esperado:** Salva no plantel, sincroniza, atualiza o nome do cabeçalho e a sugestão de anilha.

1. Abre Conta → Perfil do criador
2. Preenche nome, canaril, clube, sigla e nº do criador
3. Salva
4. Nome do cabeçalho muda
5. Nova ave já sugere a anilha com a sigla
6. Chega ao servidor

**Testes:** `test_domain.py::test_proxima_anilha`, `test_store.py::test_preferencias`, `test_vias_entrada.py::test_perfil_do_criador`

### E21 · Sair sem alterações pendentes

**Resultado esperado:** Volta para a entrada; o servidor invalida a sessão; o plantel fica no aparelho.

1. Abre Conta → Sair
2. Sem pendências: sai direto
3. Servidor recebe /auth/logout/
4. Tela de entrada
5. Arquivo do plantel preservado

**Testes:** `test_api_client.py::test_sair_sem_rede_nao_bloqueia_o_logout_local`, `test_vias_entrada.py::test_sair`

### E22 · Sair com alterações ainda sem enviar

**Resultado esperado:** O app pergunta: Cancelar fica; Sair mantém as alterações para a próxima entrada; Sincronizar e sair envia antes.

1. Fica sem internet
2. Cadastra uma ave
3. Abre Conta → Sair
4. Diálogo com Cancelar / Sincronizar e sair / Sair
5. Cada escolha leva ao resultado esperado

**Testes:** `test_api_client.py::test_sair_sem_rede_nao_bloqueia_o_logout_local`, `test_vias_entrada.py::test_sair_com_pendencias`

### E23 · Excluir conta e dados (senha certa)

**Resultado esperado:** Conta e registros apagados no servidor; dados do aparelho removidos; entrada com aviso.

1. Abre Conta → Excluir conta e dados
2. Lê o aviso de que não tem volta
3. Informa a senha
4. Confirma
5. App pede DELETE /auth/account/
6. Plantel local é apagado
7. Entrada com aviso

**Testes:** `test_api_client.py::test_dados_da_conta_e_sync`, `test_sync_integracao.py::test_conta_excluida_encerra_a_sessao`, `test_vias_entrada.py::test_excluir_conta`

### E24 · Excluir conta — senha errada ou em branco

**Resultado esperado:** O diálogo só fecha quando a senha é aceita; nada é apagado; depois de 5 erros em 1 minuto, manda aguardar.

1. Toca em excluir sem senha → campo apontado, diálogo continua
2. Informa a senha errada
3. Servidor responde 400
4. Erro no campo da senha; diálogo volta
5. Continua logado e com os dados
6. 6.ª tentativa em 1 minuto → 429 → mensagem de aguardar

**Testes:** `test_vias_entrada.py::test_excluir_conta`

### E25 · Abrir os Termos de Uso, a Política de Privacidade e a Política de Cookies

**Resultado esperado:** Os links abrem os três documentos (na entrada, no cadastro e em Conta) no navegador, no idioma do app.

1. Toca em Termos de Uso e em Política de Privacidade, na entrada
2. No cadastro, o aceite traz os dois documentos
3. Navegador abre cada endereço com o idioma do app
4. Pelo menu Conta: os três documentos

**Testes:** `test_vias_entrada.py::test_politica_de_privacidade`

### E26 · Dados locais ilegíveis (chave do aparelho trocada, arquivo corrompido)

**Resultado esperado:** O arquivo antigo é preservado à parte; o plantel volta do servidor; o app não trava.

1. Arquivo do plantel fica ilegível
2. App abre normalmente
3. Arquivo antigo é guardado com outro nome
4. Plantel é baixado de novo do servidor

**Testes:** `test_store.py::test_arquivo_ilegivel`

## S · Sincronização

Levar o que foi cadastrado para os outros aparelhos e trazer o que mudou lá.

### S01 · Aparelho novo recebe o plantel inteiro

**Resultado esperado:** Depois de entrar, o aparelho tem tudo o que está no servidor.

1. Entra na conta
2. Fila de envio vazia
3. Leitura desde o ponto 0
4. Plantel aparece no painel e na lista

**Testes:** `test_api_client.py::test_dados_da_conta_e_sync`, `test_sync.py::test_aparelho_novo_recebe_tudo`, `test_sync_integracao.py::test_contas_isoladas_e_aparelho_novo`

### S02 · Alteração feita num aparelho aparece no outro

**Resultado esperado:** O que mudou lá chega aqui na próxima sincronização.

1. Outro aparelho altera uma ave
2. Este aparelho sincroniza
3. Registro vem na leitura
4. Lista e ficha mostram o valor novo

**Testes:** `test_store.py::test_ack_por_registro`, `test_store.py::test_recebidos`, `test_vias_plantel.py::test_mudanca_de_outro_aparelho`, `test_worker.py::test_conferencia_periodica_so_com_app_em_uso`

### S03 · Sem internet: alterações ficam pendentes e enviam depois

**Resultado esperado:** Nada se perde; o app mostra quantas alterações aguardam; envia quando o sinal volta.

1. Fica sem sinal
2. Cadastra/altera aves
3. Contador de pendentes aparece
4. Sinal volta
5. Envio acontece sozinho
6. Contador zera

**Testes:** `test_vias_plantel.py::test_sem_rede_e_servidor_fora`, `test_worker.py::test_pedidos_juntos_viram_uma_execucao`, `test_worker.py::test_sem_rede_tenta_de_novo_com_espera_crescente`, `test_worker.py::test_parar_e_pedir_sem_iniciar`

### S04 · Mesma ave alterada nos dois aparelhos (conflito)

**Resultado esperado:** Prevalece a alteração mais recente; a outra fica guardada em “Alterações substituídas”.

1. Aparelho A edita sem sinal
2. Aparelho B edita depois
3. A volta a sincronizar
4. Servidor devolve a versão de B
5. A mostra a versão de B
6. Versão de A fica guardada

**Testes:** `test_store.py::test_stale_e_substituidos`, `test_sync.py::test_edicao_em_dois_aparelhos_prevalece_a_mais_recente`, `test_sync_integracao.py::test_conflito_exclusao_e_relogio`

### S05 · Alterações substituídas: restaurar ou abandonar

**Resultado esperado:** Restaurar reaplica a versão antiga como a mais recente; abandonar a remove da lista.

1. Abre Conta → Alterações substituídas
2. Vê o que ficou de fora
3. Restaurar → volta a ser a vigente e sincroniza
4. ou Abandonar → some da lista

**Testes:** `test_store.py::test_stale_e_substituidos`, `test_sync.py::test_edicao_em_dois_aparelhos_prevalece_a_mais_recente`, `test_telas_plantel.py::test_substituidos_e_recusados`, `test_vias_plantel.py::test_menu_conta`

### S06 · Exclusão feita num aparelho some no outro

**Resultado esperado:** A ave excluída desaparece em todos; quem ficou muito tempo offline não a ressuscita.

1. A exclui uma ave já sincronizada
2. Marca de exclusão vai ao servidor
3. B sincroniza → ave some
4. Aparelho que estava offline sincroniza → ave continua excluída

**Testes:** `test_sync.py::test_exclusao_propaga_e_nao_ressuscita`, `test_sync_integracao.py::test_conflito_exclusao_e_relogio`

### S07 · Relógio do aparelho adiantado

**Resultado esperado:** O servidor recusa o horário; o app corrige pelo relógio do servidor e reenvia.

1. Aparelho com data adiantada
2. Registro é enviado
3. Servidor responde clock_ahead
4. App corrige o relógio e re-carimba
5. Registro é aceito

**Testes:** `test_store.py::test_relogio_do_servidor`, `test_store.py::test_clock_ahead`, `test_sync.py::test_relogio_adiantado_do_aparelho`, `test_sync_integracao.py::test_conflito_exclusao_e_relogio`

### S08 · Registro recusado pelo servidor

**Resultado esperado:** Sai da fila, aparece em “Registros não aceitos” com o motivo; salvar de novo reenvia.

1. Registro fora da regra é enviado
2. Servidor devolve o motivo
3. Registro sai da fila (não fica tentando)
4. Aparece em Conta com o motivo
5. Salvar de novo volta à fila
6. ou Apagar remove do aparelho

**Testes:** `test_sync.py::test_registro_recusado_fica_para_o_criador`, `test_sync_integracao.py::test_conflito_exclusao_e_relogio`, `test_telas_plantel.py::test_substituidos_e_recusados`, `test_vias_plantel.py::test_menu_conta`

### S09 · “Sincronizar agora” (Conta)

**Resultado esperado:** Avisa o resultado: tudo sincronizado / erro de rede / sessão encerrada.

1. Abre Conta → Sincronizar agora
2. Execução imediata
3. Sucesso → aviso verde
4. Sem rede → aviso de erro
5. Sessão encerrada → vai para a entrada

**Testes:** `test_vias_plantel.py::test_sem_rede_e_servidor_fora`, `test_worker.py::test_pedido_manual_devolve_o_resultado`, `test_worker.py::test_sem_rede_tenta_de_novo_com_espera_crescente`

### S10 · Servidor fora do ar ou instável

**Resultado esperado:** Nada se perde: a fila continua e o app tenta de novo depois.

1. Servidor responde 5xx
2. Erro não encerra a sessão
3. Fila de envio intacta
4. Tentativa posterior funciona

**Testes:** `test_api_client.py::test_erros_por_campo_e_limite`, `test_sync.py::test_servidor_com_problema_nao_perde_nada`, `test_vias_plantel.py::test_sem_rede_e_servidor_fora`

### S11 · Voltar para o app sincroniza em seguida

**Resultado esperado:** Ao retomar o app, ele confere o servidor.

1. App fica em segundo plano
2. Outro aparelho altera algo
3. Usuário volta ao app
4. Sincronização dispara
5. Mudança aparece

**Testes:** `test_vias_plantel.py::test_mudanca_de_outro_aparelho`, `test_worker.py::test_conferencia_periodica_so_com_app_em_uso`

### S12 · Contas diferentes nunca veem dados uma da outra

**Resultado esperado:** Cada conta só lê e grava o próprio plantel, no aparelho e no servidor.

1. Conta A cadastra aves
2. Conta B sincroniza
3. B não recebe nada de A
4. Arquivos locais são separados por conta

**Testes:** `test_store.py::test_contas_isoladas`, `test_sync.py::test_contas_diferentes_nunca_dividem_o_arquivo`, `test_sync_integracao.py::test_contas_isoladas_e_aparelho_novo`

### S13 · Edição feita enquanto o envio estava a caminho não se perde

**Resultado esperado:** O registro só sai da fila quando o servidor aceitou E ele não mudou de novo.

1. Envio de uma ave começa
2. Ave é editada antes da resposta
3. Resposta chega
4. Registro continua na fila
5. A versão mais nova é enviada

**Testes:** `test_store.py::test_ack_por_registro`, `test_sync.py::test_edicao_durante_o_envio_nao_se_perde`

### S14 · Plantel grande: envio em lotes e recebimento em páginas

**Resultado esperado:** Lotes de até 200 no envio; páginas de 500 na leitura; cursor retoma de onde parou.

1. 505 registros
2. Enviados em 3 lotes
3. Lidos em 2 páginas
4. Cursor no fim

**Testes:** `test_sync_integracao.py::test_paginacao`

### S15 · Menu Conta mostra o que falta resolver

**Resultado esperado:** “Alterações substituídas (n)” e “Registros não aceitos (n)” aparecem só quando existem.

1. Há versões substituídas
2. Menu Conta mostra a entrada com a quantidade
3. Resolvidas → entrada some

**Testes:** `test_vias_plantel.py::test_menu_conta`

## P · Plantel (aves)

Cadastrar, consultar, editar, dar saída e excluir aves.

### P01 · Painel: totais e seletor de ano

**Resultado esperado:** Aves no plantel (total, machos, fêmeas) e filhotes do ano escolhido.

1. Abre o Painel
2. Totais do plantel
3. Filhotes do ano atual
4. Muda o ano com as setas
5. Muda o ano pela lista
6. Filhotes recalculam

**Testes:** `test_domain.py::test_totais_e_filtros`, `test_telas_plantel.py::test_painel`, `test_vias_plantel.py::test_painel_e_navegacao`

### P02 · Painel: últimas aves e atalhos

**Resultado esperado:** Últimas aves tocáveis; “Nova ave” abre o cadastro; “Ver todas” abre a lista.

1. Abre o Painel
2. Últimas aves listadas
3. Toque numa → ficha
4. “Nova ave” → cadastro
5. “Ver todas” → lista

**Testes:** `test_telas_plantel.py::test_painel`, `test_vias_plantel.py::test_painel_e_navegacao`

### P03 · Lista de aves: busca, filtros e “Mostrar mais”

**Resultado esperado:** Busca por anilha, nome ou cor; filtros Todas/Ativas/Inativas/Machos/Fêmeas/Filhotes.

1. Abre Aves
2. Todas as aves
3. Digita na busca
4. Escolhe um filtro
5. Plantel grande → mostra 40 e oferece “Mostrar mais”

**Testes:** `test_domain.py::test_totais_e_filtros`, `test_telas_plantel.py::test_lista_busca_e_filtros`, `test_telas_plantel.py::test_lista_grande_pagina`

### P04 · Cadastrar ave nova (caminho completo)

**Resultado esperado:** Ave salva no aparelho, entra na fila de envio e chega ao servidor.

1. “Nova ave”
2. Anilha do ano já é sugerida
3. Preenche os dados
4. Salva
5. Ave aparece na lista e no painel
6. Fica pendente
7. É enviada ao servidor

**Testes:** `test_domain.py::test_proxima_anilha`, `test_telas_plantel.py::test_formulario_salva_e_valida`, `test_telas_plantel.py::test_escolha_e_data`, `test_vias_plantel.py::test_cadastrar_ave_e_validacoes`

### P05 · Validações da ave

**Resultado esperado:** Anilha obrigatória e única no ano; ano entre 1900 e 2100; saída não antes do nascimento.

1. Anilha vazia → campo
2. Anilha repetida no ano → campo
3. Ano inválido → campo
4. Saída antes do nascimento → campo

**Testes:** `test_domain.py::test_normalizar_ave`, `test_domain.py::test_anilha_unica`, `test_store.py::test_anilha_duplicada`, `test_telas_plantel.py::test_formulario_salva_e_valida`, `test_vias_plantel.py::test_cadastrar_ave_e_validacoes`

### P06 · Escolher pai e mãe

**Resultado esperado:** Só machos para pai e só fêmeas para mãe; a ave não pode ser a própria mãe; sem ciclo.

1. Abre o cadastro
2. Toca em Pai → só machos
3. Toca em Mãe → só fêmeas
4. Salva
5. Ficha mostra os pais
6. Parentesco que fecharia ciclo é recusado

**Testes:** `test_domain.py::test_parentesco`, `test_pedigree.py::test_referencia_pendente_e_ciclo`, `test_telas_plantel.py::test_formulario_pai_mae_e_edicao`, `test_vias_plantel.py::test_pais_e_edicao`

### P07 · Editar ave

**Resultado esperado:** As alterações são salvas, voltam para a tela de origem e sincronizam.

1. Abre a ficha → Editar ave
2. Altera um campo
3. Salva
4. Ficha mostra o valor novo
5. Alteração é enviada

**Testes:** `test_telas_plantel.py::test_formulario_pai_mae_e_edicao`, `test_vias_plantel.py::test_pais_e_edicao`

### P08 · Registrar a saída da ave

**Resultado esperado:** Com a saída informada, a ave deixa de contar no plantel e aparece em Inativas.

1. Edita a ave
2. Escolhe o tipo de saída e a data
3. Salva
4. Total do plantel diminui
5. Ave aparece em Inativas

**Testes:** `test_vias_plantel.py::test_registrar_saida`

### P09 · Excluir ave sem vínculos

**Resultado esperado:** Pede confirmação, apaga em todos os aparelhos e volta para a tela anterior.

1. Abre a ficha → Excluir
2. Confirma
3. Ave some
4. Volta para a tela anterior
5. Exclusão é enviada

**Testes:** `test_domain.py::test_pode_excluir`, `test_store.py::test_excluir_ave`, `test_telas_plantel.py::test_formulario_pai_mae_e_edicao`, `test_vias_plantel.py::test_excluir_ave`

### P10 · Excluir ave com filhos ou acasalamento

**Resultado esperado:** Bloqueado, com a orientação de registrar a saída para não perder o pedigree.

1. Abre a ficha de uma ave com filhos
2. Toca em Excluir
3. Diálogo explica o motivo
4. Ave continua lá

**Testes:** `test_domain.py::test_pode_excluir`, `test_store.py::test_excluir_com_vinculos`, `test_telas_plantel.py::test_formulario_pai_mae_e_edicao`, `test_vias_plantel.py::test_excluir_ave`

### P11 · Ficha da ave

**Resultado esperado:** Dados, origem, situação, pais (tocáveis), filhos, acasalamentos e anotações.

1. Abre a ficha
2. Dados e situação
3. Pais
4. Filhos
5. Acasalamentos
6. Anotações
7. Toque num parente abre a ficha dele

**Testes:** `test_domain.py::test_rotulos`, `test_telas_plantel.py::test_ficha`

### P12 · Navegação: barra inferior, voltar e empilhamento

**Resultado esperado:** As abas trocam de tela; a seta de voltar e o botão Voltar do Android retornam por onde veio. Do lado do cliente, o comportamento é provado em prova_cliente (Dart).

1. Barra inferior troca de aba
2. Lista → ficha → ficha do pai → ficha da avó
3. Voltar desfaz uma por vez
4. Na tela de entrada: não há para onde voltar
5. Criar conta e Recuperar senha: Voltar volta para a entrada
6. Numa aba: não há para onde voltar; o app segue aberto
7. Empilhadas: desfaz uma por vez, como a seta
8. Aba que não abre: fica a atual, e o Voltar continua certo
9. A tela para onde se volta não abre: fica nesta, avisa e registra o erro
10. Se nem o aviso sair: o sistema ainda recebe resposta
11. No bloqueio por digital: o Voltar não pula a digital
12. Logo depois de criar a conta: Voltar segue para o painel, como “Agora não”

**Testes:** `test_vias_plantel.py::test_painel_e_navegacao`, `test_vias_plantel.py::test_botao_voltar_do_sistema`

### P13 · As telas se atualizam sozinhas

**Resultado esperado:** Painel e listas repintam quando um dado muda (edição local ou sincronização).

1. Lista aberta
2. Dado muda
3. Lista atualiza sem reabrir

**Testes:** `test_telas_plantel.py::test_painel`, `test_vias_plantel.py::test_painel_e_navegacao`

## G · Consulta e genealogia

Pedigree em tabela, árvore genealógica e PDF.

### G01 · Buscar ave e ver o pedigree em tabela

**Resultado esperado:** Tabela com a ave, pais, avós, bisavós e tataravós; ancestral tocado abre a ficha.

1. Abre Consulta
2. Busca pela anilha
3. Toca na ave
4. Tabela do pedigree: 5 gerações
5. Ancestral tocado abre a ficha
6. Voltar reencontra o mesmo pedigree

**Testes:** `test_pedigree.py::test_quatro_geracoes`, `test_pedigree.py::test_linhas_da_tabela`, `test_vias_consulta.py::test_buscar_e_ver_tabela`

### G02 · Alternar para a árvore genealógica

**Resultado esperado:** Árvore com a ave à esquerda e uma coluna por geração de ancestrais. Árvore maior que a tela abre com a ave no meio e arrasta até o fim, sem corte. Pinça (ou roda do mouse) para zoom; botões − e + mantêm no meio o que estava no meio.

1. Alterna tabela/árvore
2. Árvore abre com a ave no meio
3. Arrasta até o fim
4. Pinça ou roda do mouse para zoom
5. Botões − e +
6. Volta ao tamanho
7. Casa da árvore abre a ficha

**Testes:** `test_pedigree.py::test_posicoes_da_arvore`, `test_vias_consulta.py::test_arvore_genealogica`, `test_vias_consulta.py::test_zoom_dos_botoes_mantem_o_centro`

### G03 · Ave sem pais conhecidos

**Resultado esperado:** As casas vazias aparecem como “não informado”; pai que ainda não chegou de outro aparelho aparece como “não encontrada no plantel”.

1. Consulta ave sem filiação
2. Casas marcadas como não informadas
3. Pai que não chegou de outro aparelho
4. A árvore mostra o mesmo

**Testes:** `test_pedigree.py::test_pais_nao_informados`, `test_pedigree.py::test_referencia_pendente_e_ciclo`, `test_pedigree.py::test_linhas_da_tabela`, `test_pedigree_pdf.py::test_sem_perfil_e_sem_filiacao`, `test_vias_consulta.py::test_ave_sem_pais_conhecidos`

### G04 · Gerar PDF do pedigree

**Resultado esperado:** PDF com cabeçalho do criador; compartilhar e salvar.

1. Toca em Gerar PDF
2. PDF é gerado com o cabeçalho do criador
3. Compartilhar
4. ou Salvar no aparelho
5. Desistir de salvar
6. Falha ao compartilhar ou salvar

**Testes:** `test_paleta_pdf.py::test_pedigree_e_ficha_saem_na_tinta`, `test_pedigree_pdf.py::test_pdf_com_cabecalho_e_cinco_geracoes`, `test_pedigree_pdf.py::test_sem_perfil_e_sem_filiacao`, `test_pedigree_pdf.py::test_textos_dificeis_nao_quebram`, `test_vias_consulta.py::test_gerar_pdf_do_pedigree`

### G05 · Abrir a genealogia a partir da ficha

**Resultado esperado:** “Ver genealogia” abre já na árvore da ave, com seta para voltar; a tabela do pedigree fica a um toque.

1. Abre a ficha
2. Toca em Ver genealogia
3. A árvore abre com a ave
4. Tabela do pedigree a um toque
5. Voltar retorna à ficha
6. Tocar na aba de novo começa outra consulta

**Testes:** `test_telas_plantel.py::test_ficha`, `test_vias_consulta.py::test_genealogia_pela_ficha`

### G06 · Consulta sem aves ou com ave inexistente

**Resultado esperado:** Explica que não há aves ou que a anilha não foi encontrada.

1. Consulta vazia
2. Busca por anilha que não existe
3. Ave excluída em outro aparelho durante a consulta

**Testes:** `test_vias_consulta.py::test_consulta_sem_ave`

## R · Reprodução

Acasalamentos, linha do tempo, filhotes e ficha para impressão.

### R01 · Lista de acasalamentos por ano

**Resultado esperado:** Acasalamentos do ano escolhido, com gaiola, casal e a última etapa alcançada.

1. Abre Reprodução: sem acasalamentos, orienta
2. Cadastro aparece na lista do ano
3. Do mais recente para o mais antigo
4. Muda o ano com as setas
5. Muda o ano pela lista

**Testes:** `test_reproducao.py::test_acasalamentos_do_ano`, `test_vias_reproducao.py::test_lista_por_ano`

### R02 · Cadastrar acasalamento

**Resultado esperado:** Gaiola, macho, fêmea, datas, ovos e filhotes; vai para a lista e para o servidor.

1. Atalho do Painel → cadastro
2. Preenche gaiola, macho, fêmea, datas, ovos e filhotes
3. Salva
4. Aparece na lista, com a última etapa
5. Chega ao servidor

**Testes:** `test_vias_reproducao.py::test_cadastrar_acasalamento`

### R03 · Validações do acasalamento

**Resultado esperado:** As listas de macho e de fêmea só oferecem aves do sexo certo; o que falta ou está fora de ordem é apontado no campo e nada é gravado. Sexo trocado e mesma ave são recusados pelas regras, mesmo num registro que chegue de outro aparelho.

1. Sem macho e sem fêmea → erro em cada campo
2. Datas fora de ordem → erro na etapa
3. Número inválido → erro
4. Corrigido: salva

**Testes:** `test_domain.py::test_acasalamento`, `test_vias_reproducao.py::test_validacoes_do_acasalamento`

### R04 · Detalhe com a linha do tempo

**Resultado esperado:** Juntou → postura → choca → nascimento → separação, com as datas e o que ainda não aconteceu.

1. Abre o acasalamento
2. Linha do tempo: cada etapa com a sua data
3. O que ainda não aconteceu fica à parte
4. Toque no macho abre a ficha; voltar reencontra o acasalamento
5. Edita as etapas
6. A alteração chega ao servidor

**Testes:** `test_reproducao.py::test_etapa_e_linha_do_tempo`, `test_vias_reproducao.py::test_detalhe_e_linha_do_tempo`

### R05 · Registrar filhotes

**Resultado esperado:** Cria aves já ligadas ao pai, à mãe e ao acasalamento, com anilha sugerida.

1. Abre o acasalamento → Registrar filhotes
2. Anilhas sugeridas em sequência
3. Salva o lote
4. Cada filhote é uma ave do plantel, ligada ao casal
5. Filhotes aparecem na ficha dos pais
6. Chega ao servidor já ligado

**Testes:** `test_reproducao.py::test_anilhas_em_sequencia`, `test_reproducao.py::test_filhotes_entram_inteiros`, `test_store.py::test_filhotes_ligados_ao_casal`, `test_vias_reproducao.py::test_registrar_filhotes`

### R06 · Filhote com anilha repetida

**Resultado esperado:** O lote inteiro é recusado; nenhum filhote entra pela metade.

1. Dois filhotes com a mesma anilha
2. Salva → o erro aponta a linha repetida
3. Nada é gravado
4. Anilha que já existe no plantel: o lote também para

**Testes:** `test_reproducao.py::test_filhotes_entram_inteiros`, `test_vias_reproducao.py::test_filhote_com_anilha_repetida`

### R07 · Editar ou excluir acasalamento

**Resultado esperado:** Os filhos perdem o vínculo com a gaiola, mas continuam com pai e mãe.

1. Cancelar não faz nada
2. Exclui o acasalamento
3. Filhos mantêm pai e mãe
4. Também pela edição; e chega ao servidor

**Testes:** `test_reproducao.py::test_excluir_acasalamento_mantem_os_pais`, `test_vias_reproducao.py::test_excluir_acasalamento`

### R08 · Ficha de anotações em PDF para impressão

**Resultado esperado:** Ficha dos acasalamentos do ano, 4 por página, para imprimir; compartilhar e salvar.

1. Toca em Ficha para impressão: o PDF é gerado
2. Compartilhar
3. …ou Salvar no aparelho
4. Ano sem acasalamento: explica em vez de gerar

**Testes:** `test_paleta_pdf.py::test_pedigree_e_ficha_saem_na_tinta`, `test_reproducao_pdf.py::test_quatro_por_pagina`, `test_reproducao_pdf.py::test_gaiola_e_casal`, `test_reproducao_pdf.py::test_sem_acasalamento`, `test_vias_reproducao.py::test_ficha_de_anotacoes`

### R09 · Acasalamentos aparecem na ficha de cada ave

**Resultado esperado:** A ficha da ave lista as gaiolas em que ela está, com a parceira e a data.

1. Abre a ficha de um reprodutor
2. Toque no acasalamento abre o detalhe
3. Na ficha da fêmea também

**Testes:** `test_vias_reproducao.py::test_acasalamentos_na_ficha_da_ave`

## X · Entrega e operação

Build, servidor, arranque e o que acontece quando algo dá errado.

### X01 · Build de validação do APK

**Resultado esperado:** APK de teste gerado no ambiente isolado, com manifesto conferido: sem backup, sem Android TV e com http:// simples liberado só neste tipo de build.

1. Fontes sincronizadas
2. Versões Dart travadas
3. Build
4. Manifesto conferido: backup, Android TV, http simples

**Testes:** `test_ferramentas_build.py::test_endereco_do_servidor`, `test_ferramentas_build.py::test_enderecos_do_apk_de_teste`, `test_ferramentas_build.py::test_enderecos_de_producao`, `test_ferramentas_build.py::test_manifesto_do_apk_de_teste`, `test_ferramentas_build.py::test_manifesto_do_build_de_loja`

### X02 · Servidor: testes e roteiro HTTP

**Resultado esperado:** Suíte do servidor passa; roteiro por HTTP real contra o servidor de pé.

1. manage.py test
2. Servidor sobe em banco temporário
3. Roteiro HTTP

**Testes:** _sem teste_

### X03 · Arranque do app

**Resultado esperado:** Sem sessão abre a entrada; com sessão salva abre o painel; nenhuma exceção em thread.

1. Arranca sem sessão
2. Arranca com sessão

**Testes:** `test_smoke_boot.py::test_arranque_sem_sessao`, `test_smoke_boot.py::test_arranque_com_sessao`

### X04 · Erro inesperado fica registrado

**Resultado esperado:** O app não fecha; o erro fica registrado com a tela e a ação, sobrevive a reiniciar e Diagnóstico o mostra.

1. Ação do criador falha
2. Erro é registrado com tela e ação e por onde passou
3. Mensagem amigável aparece e o app segue
4. Tela que não abre: fica a anterior e o erro fica registrado
5. Diagnóstico lista o erro (na entrada ou em Conta), copia e compartilha o relatório
6. Erro de uma execução anterior continua lá depois de reiniciar

**Testes:** `test_diagnostico.py::test_registro_traz_tela_acao_e_rastro`, `test_diagnostico.py::test_erro_esperado_nao_e_registrado`, `test_diagnostico.py::test_repeticao_conta_e_limite_guarda_os_recentes`, `test_diagnostico.py::test_registro_sobrevive_a_reiniciar`, `test_diagnostico.py::test_excecao_que_ninguem_tratou`, `test_diagnostico.py::test_falha_interna_nunca_derruba`, `test_diagnostico.py::test_dialogo_mostra_lista_e_entrega_relatorio`, `test_vias_entrada.py::test_erro_fica_registrado`

## I · Idioma

Escolher o idioma pelas bandeiras e ver o app inteiro traduzido.

### I01 · Escolher o idioma na tela de entrada

**Resultado esperado:** A bandeira do idioma em uso abre a lista de idiomas; escolher um remonta a entrada no idioma novo, que fica guardado para as próximas vezes.

1. Toca na bandeira do idioma em uso
2. Lista de idiomas é aberta
3. Escolhe um idioma
4. A tela de entrada é remontada no idioma novo
5. O cadastro também vem no idioma novo, com os documentos do site
6. Fecha e abre o app: continua no idioma escolhido
7. Volta ao português pelo mesmo caminho

**Testes:** `test_idioma.py::test_idioma_pela_bandeira_na_entrada`

### I02 · Escolher o idioma no menu Conta

**Resultado esperado:** As bandeiras no menu Conta trocam o idioma na hora: a tela aberta é remontada e o servidor passa a receber o idioma do app.

1. Abre o menu Conta
2. Toca numa bandeira
3. O menu fecha e a tela aberta é remontada no idioma novo
4. Os pedidos ao servidor vão com o idioma do app
5. Volta ao português pelo mesmo caminho

**Testes:** `test_idioma.py::test_idioma_pelo_menu_conta`

### I03 · Textos do app nos cinco idiomas

**Resultado esperado:** Toda frase que o app mostra tem tradução em inglês, espanhol, francês, italiano e alemão, com os mesmos campos.

1. Frases do app são recolhidas do código
2. Cada idioma tem todas as frases
3. Os campos de cada frase coincidem

**Testes:** `test_idioma.py::test_catalogos_completos`
