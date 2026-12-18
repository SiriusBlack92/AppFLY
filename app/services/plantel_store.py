# ============================================================
# services/plantel_store.py — Banco local do plantel
# ------------------------------------------------------------
# Um arquivo JSON CIFRADO por conta (services/crypto.py) guarda:
#   registros      — aves, acasalamentos e preferências, por entity+id
#   outbox         — chaves com alteração local ainda não enviada
#   no_servidor    — chaves que o servidor já conhece (em alguma versão)
#   bloqueados     — chaves que o servidor recusou (o criador resolve)
#   cursor         — ponto da última leitura incremental do servidor
#   offset_relogio — relógio do servidor menos o do aparelho (segundos)
#   substituidos   — versões locais vencidas por outra mais recente
# Toda gravação é atômica e exige a sessão ativa (session_scope): uma
# conta nunca lê nem grava o plantel de outra.
#
# Regra da sincronização, registro a registro: prevalece a alteração com
# `updated_at` mais recente. O carimbo segue o relógio do SERVIDOR, para
# um aparelho com data errada não vencer (nem perder) sempre.
# ============================================================
import hashlib
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from services import domain, session_scope
from services import protected_files as files
from services.data_paths import DATA_DIR
from services.i18n import t

FORMATO_INSTANTE = "%Y-%m-%dT%H:%M:%S.%f+00:00"
ENVIO_LOTE = 200
ID_PREFS = "prefs"
ENVELOPE = ("entity", "id", "updated_at", "deleted")
_MAX_SUBSTITUIDOS = 50


class AcaoInvalida(Exception):
    """Regra do plantel impediu a ação; a mensagem vai para o criador."""


def novo_id() -> str:
    return uuid.uuid4().hex


def normalizar_instante(texto) -> str:
    """Qualquer ISO-8601 → o formato fixo do app (comparável como texto)."""
    try:
        instante = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise ValueError(
            f"Instante inválido: {texto!r}"  # i18n: não traduzir — mensagem interna, vai para o registro
        ) from None  # o texto diz tudo; a causa não ajuda
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=UTC)
    return instante.astimezone(UTC).strftime(FORMATO_INSTANTE)


def _chave(entity, registro_id) -> str:
    return f"{entity}:{registro_id}"


def _instante(texto: str) -> datetime:
    """Carimbo no formato do app → datetime COM fuso (sempre UTC).

    strptime com '+00:00' literal devolve um datetime sem fuso; usado em
    contas, ele seria tratado como hora local (3 horas de erro no Brasil).
    """
    return datetime.strptime(texto, FORMATO_INSTANTE).replace(tzinfo=UTC)


def _dividir(chave: str) -> tuple:
    entity, _, registro_id = chave.partition(":")
    return entity, registro_id


def _arquivo() -> Path:
    owner = session_scope.current_owner()
    if not owner:
        raise session_scope.SessionChanged(t("Entre na conta antes de abrir o plantel."))
    return Path(DATA_DIR) / "plantel" / (hashlib.sha256(owner.encode()).hexdigest() + ".json")


class PlantelStore:
    """Plantel da conta ativa. Chame carregar() uma vez por sessão.

    Os dicionários devolvidos pelas consultas são cópias rasas: sirva-se
    deles para exibir, nunca para gravar — gravação passa pelos métodos
    salvar_*, que validam, carimbam e põem na fila de envio.
    """

    def __init__(self):
        self._dados = None
        self._dono = None  # conta dona deste plantel: nenhum acesso cruza contas
        # True quando o arquivo local não pôde ser lido e o plantel
        # precisa vir inteiro do servidor.
        self.recuperado = False

    @property
    def carregado(self) -> bool:
        return self._dados is not None

    def _check(self):
        """O plantel pertence à conta que o carregou. Depois de um logout ou
        de troca de conta, o objeto antigo nem lê nem grava (o arquivo da
        conta nova jamais recebe dados da anterior)."""
        if self._dados is None:
            raise RuntimeError(t("O plantel ainda não foi carregado."))
        session_scope.check()
        if session_scope.current_owner() != self._dono:
            raise session_scope.SessionChanged(t("A sessão mudou; o plantel da conta anterior foi fechado."))

    # ----------------------------------------------------------
    # Carga e gravação
    # ----------------------------------------------------------

    def carregar(self):
        with session_scope.lock:
            session_scope.check()
            self.recuperado = False
            caminho = _arquivo()
            try:
                dados = files.read(caminho, {})
            except files.StorageCorruption:
                # Ilegível (chave perdida, arquivo corrompido): preserva à
                # parte e recomeça — o servidor devolve o plantel na
                # próxima sincronização. Nunca bloqueia o criador fora do app.
                caminho.with_name(f"{caminho.stem}-ilegivel-{int(time.time())}{caminho.suffix}").write_bytes(
                    caminho.read_bytes()
                )
                caminho.unlink()
                dados, self.recuperado = {}, True
                print("[STORE] arquivo local ilegível; preservado, plantel virá do servidor", flush=True)
            self._dono = session_scope.current_owner()
            self._dados = self._estrutura(dados)
            self._publicar_status()
        return self

    @staticmethod
    def _estrutura(dados: dict) -> dict:
        registros = dados.get("registros") if isinstance(dados.get("registros"), dict) else {}
        limpos = {entity: {} for entity in ("bird", "mating", "prefs")}
        for entity, baldes in registros.items():
            if entity in limpos and isinstance(baldes, dict):
                limpos[entity] = {k: v for k, v in baldes.items() if isinstance(v, dict)}
        return {
            "versao": 1,
            "cursor": int(dados.get("cursor") or 0),
            "offset_relogio": float(dados.get("offset_relogio") or 0.0),
            "registros": limpos,
            "outbox": [c for c in dados.get("outbox", []) if isinstance(c, str)],
            "no_servidor": [c for c in dados.get("no_servidor", []) if isinstance(c, str)],
            "bloqueados": [c for c in dados.get("bloqueados", []) if isinstance(c, str)],
            "recarimbados": [c for c in dados.get("recarimbados", []) if isinstance(c, str)],
            "substituidos": [s for s in dados.get("substituidos", []) if isinstance(s, dict)],
            # motivo (dado pelo servidor) de cada registro recusado
            "motivos": {
                k: v for k, v in (dados.get("motivos") or {}).items() if isinstance(k, str) and isinstance(v, str)
            },
            "ultimo_sync": dados.get("ultimo_sync"),
        }

    def _salvar(self):
        files.write(_arquivo(), self._dados)
        self._publicar_status()

    def _publicar_status(self):
        from services import app_state

        app_state.set_status(pending=len(self._dados["outbox"]))

    def _novo_instante(self, anterior=None) -> str:
        """Agora em UTC pelo relógio do servidor; nunca igual nem anterior
        ao carimbo que está sendo substituído (a edição mais nova vence)."""
        instante = datetime.now(UTC) + timedelta(seconds=self._dados["offset_relogio"])
        if anterior:
            try:
                anterior_iso = normalizar_instante(anterior)
                if anterior_iso >= instante.strftime(FORMATO_INSTANTE):
                    instante = _instante(anterior_iso) + timedelta(microseconds=1)
            except ValueError:
                pass
        return instante.strftime(FORMATO_INSTANTE)

    def _registro(self, entity, registro_id):
        return self._dados["registros"][entity].get(registro_id)

    def _vivos(self, entity) -> list:
        with session_scope.lock:
            self._check()
            return [dict(r) for r in self._dados["registros"][entity].values() if not r.get("deleted")]

    def _pendurar(self, chave):
        if chave not in self._dados["outbox"]:
            self._dados["outbox"].append(chave)
        if chave in self._dados["bloqueados"]:
            self._dados["bloqueados"].remove(chave)
        self._dados["motivos"].pop(chave, None)
        if chave in self._dados["recarimbados"]:
            self._dados["recarimbados"].remove(chave)

    def _despendurar(self, chave):
        if chave in self._dados["outbox"]:
            self._dados["outbox"].remove(chave)

    def _liberar(self, chave):
        """O servidor mandou uma versão deste registro: sai da lista de recusados."""
        if chave in self._dados["bloqueados"]:
            self._dados["bloqueados"].remove(chave)
        self._dados["motivos"].pop(chave, None)

    def _conhecer(self, chave):
        """Passa a contar como existente no servidor (em alguma versão)."""
        if chave not in self._dados["no_servidor"]:
            self._dados["no_servidor"].append(chave)

    # ----------------------------------------------------------
    # Consultas
    # ----------------------------------------------------------

    def ave(self, ave_id):
        with session_scope.lock:
            self._check()
            registro = self._registro("bird", ave_id) if ave_id else None
        return dict(registro) if registro and not registro.get("deleted") else None

    def aves(self) -> list:
        return self._vivos("bird")

    def acasalamento(self, registro_id):
        with session_scope.lock:
            self._check()
            registro = self._registro("mating", registro_id) if registro_id else None
        return dict(registro) if registro and not registro.get("deleted") else None

    def acasalamentos(self) -> list:
        return self._vivos("mating")

    def preferencias(self) -> dict:
        with session_scope.lock:
            self._check()
            registro = self._registro("prefs", ID_PREFS) or {}
            return {campo: registro.get(campo, padrao) for campo, padrao in domain.CAMPOS_PREFS.items()}

    def filhos_de(self, ave_id) -> list:
        return [a for a in self.aves() if ave_id in (a.get("pai_id"), a.get("mae_id"))]

    def acasalamentos_de(self, ave_id) -> list:
        return [m for m in self.acasalamentos() if ave_id in (m.get("macho_id"), m.get("femea_id"))]

    def pendentes(self) -> int:
        with session_scope.lock:
            self._check()
            return len(self._dados["outbox"])

    def cursor(self) -> int:
        with session_scope.lock:
            self._check()
            return self._dados["cursor"]

    def ultimo_sync(self):
        with session_scope.lock:
            self._check()
            return self._dados["ultimo_sync"]

    def bloqueados(self) -> list:
        with session_scope.lock:
            self._check()
            return list(self._dados["bloqueados"])

    def substituidos(self) -> list:
        with session_scope.lock:
            self._check()
            return [dict(s) for s in self._dados["substituidos"]]

    def sugestao_anilha(self, ano: int) -> str:
        anilha, _prefixo, _numero = domain.proxima_anilha(self.aves(), self.preferencias(), ano)
        return anilha

    def sugestoes_de_anilha(self, ano: int, quantidade: int = 1) -> list:
        """As próximas anilhas do ano, em sequência, sem repetir."""
        return domain.proximas_anilhas(self.aves(), self.preferencias(), ano, quantidade)

    # ----------------------------------------------------------
    # Escrita
    # ----------------------------------------------------------

    def _gravar(self, entity, registro_id, campos, salvar=True) -> dict:
        anterior = self._registro(entity, registro_id) or {}
        registro = {
            "entity": entity,
            "id": registro_id,
            "updated_at": self._novo_instante(anterior.get("updated_at")),
            "deleted": False,
            **campos,
        }
        self._dados["registros"][entity][registro_id] = registro
        self._pendurar(_chave(entity, registro_id))
        if salvar:
            self._salvar()
        return dict(registro)

    def _apagar(self, entity, registro_id):
        """Exclui. Registro que já está no servidor vira marca de exclusão
        (apagando lá também); registro que nunca saiu do aparelho some direto."""
        chave = _chave(entity, registro_id)
        if chave not in self._dados["no_servidor"]:
            self._dados["registros"][entity].pop(registro_id, None)
            self._despendurar(chave)
            return
        registro = self._registro(entity, registro_id) or {"entity": entity, "id": registro_id}
        registro = dict(registro, deleted=True, updated_at=self._novo_instante(registro.get("updated_at")))
        self._dados["registros"][entity][registro_id] = registro
        self._pendurar(chave)

    def salvar_ave(self, dados: dict) -> dict:
        with session_scope.lock:
            self._check()
            campos = domain.validar_ave(dados, self.ave, self.aves)
            registro_id = str(dados.get("id") or "") or novo_id()
            return self._gravar("bird", registro_id, campos)

    def salvar_saida(self, ave_id, saida_tipo, saida_data) -> dict:
        """Registra a saída do plantel (venda, troca, doação, óbito)."""
        with session_scope.lock:
            self._check()
            ave = self.ave(ave_id)
            if ave is None:
                raise AcaoInvalida(t("Ave não encontrada."))
            ave.update(saida_tipo=saida_tipo, saida_data=saida_data)
            campos = domain.validar_ave(ave, self.ave, self.aves)
            return self._gravar("bird", ave_id, campos)

    def excluir_ave(self, ave_id):
        with session_scope.lock:
            self._check()
            ave = self.ave(ave_id)
            if ave is None:
                raise AcaoInvalida(t("Ave não encontrada."))
            motivo = domain.pode_excluir_ave(ave, self.aves(), self.acasalamentos())
            if motivo:
                raise AcaoInvalida(motivo)
            self._apagar("bird", ave_id)
            self._salvar()

    def salvar_acasalamento(self, dados: dict) -> dict:
        with session_scope.lock:
            self._check()
            campos = domain.validar_acasalamento(dados, self.ave)
            registro_id = str(dados.get("id") or "") or novo_id()
            return self._gravar("mating", registro_id, campos)

    def excluir_acasalamento(self, registro_id):
        with session_scope.lock:
            self._check()
            if self.acasalamento(registro_id) is None:
                raise AcaoInvalida(t("Acasalamento não encontrado."))
            # Os filhos perdem o vínculo com o acasalamento, mas seguem com pai e mãe.
            for ave in self._dados["registros"]["bird"].values():
                if ave.get("mating_id") == registro_id and not ave.get("deleted"):
                    ave["mating_id"] = ""
                    ave["updated_at"] = self._novo_instante(ave.get("updated_at"))
                    self._pendurar(_chave("bird", ave["id"]))
            self._apagar("mating", registro_id)
            self._salvar()

    def salvar_preferencias(self, dados: dict) -> dict:
        with session_scope.lock:
            self._check()
            campos = domain.validar_prefs(dados)
            return self._gravar("prefs", ID_PREFS, campos)

    def registrar_filhotes(self, registro_id, filhotes: list) -> list:
        """Cria aves já ligadas ao pai, à mãe e ao acasalamento.

        Um erro de validação aponta a linha do filhote: a chave é
        "campo_número" (anilha_2, por exemplo), para o formulário marcar o
        campo certo. Nada é gravado enquanto houver um filhote inválido."""
        with session_scope.lock:
            self._check()
            acasalamento = self.acasalamento(registro_id)
            if acasalamento is None:
                raise AcaoInvalida(t("Acasalamento não encontrado."))
            validados, anilhas = [], set()
            for numero, item in enumerate(filhotes, start=1):
                dados = {k: v for k, v in dict(item).items() if k != "id"}
                dados.update(
                    pai_id=acasalamento["macho_id"],
                    mae_id=acasalamento["femea_id"],
                    mating_id=registro_id,
                    entrada_tipo="NASCIMENTO",
                )
                dados.setdefault("data_nascimento", acasalamento.get("data_nascimento") or "")
                if not dados.get("entrada_data"):
                    dados["entrada_data"] = dados["data_nascimento"]
                try:
                    campos = domain.validar_ave(dados, self.ave, self.aves)
                except domain.ValidationError as err:
                    raise domain.ValidationError(
                        {f"{campo}_{numero}": mensagem for campo, mensagem in err.erros.items()}
                    ) from None
                chave = (campos["anilha"], campos["ano"])
                # Nenhum filhote do lote está gravado ainda: a anilha repetida
                # dentro do próprio lote precisa ser conferida aqui.
                if chave in anilhas:
                    raise domain.ValidationError({f"anilha_{numero}": t("Anilha repetida neste lote")})
                anilhas.add(chave)
                validados.append(campos)
            criadas = [self._gravar("bird", novo_id(), campos, salvar=False) for campos in validados]
            self._salvar()
            return criadas

    # ----------------------------------------------------------
    # Sincronização
    # ----------------------------------------------------------

    def para_envio(self, limite: int = ENVIO_LOTE) -> list:
        """Cópias dos registros pendentes, na ordem em que foram alterados."""
        with session_scope.lock:
            pendentes = self._dados["outbox"][:limite]
            saida = []
            for chave in pendentes:
                entity, registro_id = _dividir(chave)
                registro = self._registro(entity, registro_id)
                if registro is not None:
                    saida.append(dict(registro))
            return saida

    def confirmar_envio(self, enviados, aplicados, stale=(), invalid=()):
        """Resultado do push. Um registro SÓ sai da fila quando o servidor o
        aceitou E ele não foi editado de novo enquanto a resposta voltava."""
        with session_scope.lock:
            self._check()
            por_id = {r["id"]: r for r in enviados}
            mudou = False
            for registro_id in aplicados:
                enviado = por_id.get(registro_id)
                if not enviado:
                    continue
                entity = enviado["entity"]
                chave = _chave(entity, registro_id)
                atual = self._registro(entity, registro_id)
                self._conhecer(chave)
                if atual is None or atual["updated_at"] != enviado["updated_at"]:
                    continue
                self._despendurar(chave)
                if chave in self._dados["recarimbados"]:
                    self._dados["recarimbados"].remove(chave)
                if atual.get("deleted"):
                    # Marca de exclusão cumpriu seu papel lá; aqui não precisa ficar.
                    del self._dados["registros"][entity][registro_id]
            for servidor in stale:
                mudou = self._receber(servidor) or mudou
            for item in invalid:
                mudou = self._recusado(item, por_id) or mudou
            self._salvar()
            return mudou

    def aplicar_recebidos(self, recebidos) -> bool:
        """Aplica o que veio no pull. Devolve True se algo mudou na tela."""
        with session_scope.lock:
            self._check()
            mudou = False
            for servidor in recebidos:
                try:
                    mudou = self._receber(servidor) or mudou
                except (ValueError, KeyError) as err:
                    print(f"[SYNC] registro ignorado: {err}", flush=True)
            self._salvar()
            return mudou

    def _receber(self, servidor: dict) -> bool:
        """Aplica UM registro vindo do servidor (skip-if-pending: edição
        local mais nova segue na fila e vence no próximo envio)."""
        limpo = {k: v for k, v in servidor.items() if k != "seq"}
        limpo["updated_at"] = normalizar_instante(servidor.get("updated_at"))
        limpo["deleted"] = bool(servidor.get("deleted"))
        entity, registro_id = limpo["entity"], limpo["id"]
        chave = _chave(entity, registro_id)
        local = self._registro(entity, registro_id)
        pendente = chave in self._dados["outbox"]
        self._conhecer(chave)
        if pendente and local is not None and local["updated_at"] > limpo["updated_at"]:
            return False
        if pendente and local is not None and local["updated_at"] != limpo["updated_at"]:
            self._guardar_substituido(local)  # a versão local perdeu; fica guardada
        if limpo["deleted"]:
            self._dados["registros"][entity].pop(registro_id, None)
            self._despendurar(chave)
            self._liberar(chave)
            return local is not None
        if local is None or pendente or local["updated_at"] != limpo["updated_at"]:
            self._dados["registros"][entity][registro_id] = limpo
            self._despendurar(chave)
            self._liberar(chave)
            return True
        return False

    def _recusado(self, item, por_id) -> bool:
        registro_id = item.get("id")
        enviado = por_id.get(registro_id)
        if not enviado:
            return False
        entity = enviado["entity"]
        chave = _chave(entity, registro_id)
        atual = self._registro(entity, registro_id)
        if atual is None or atual["updated_at"] != enviado["updated_at"]:
            return False
        if item.get("reason") == "clock_ahead" and chave not in self._dados["recarimbados"]:
            # O horário do servidor foi corrigido desde o envio: carimba de
            # novo (agora certo) e tenta mais uma vez.
            atual["updated_at"] = self._novo_instante()
            self._dados["recarimbados"].append(chave)
            return False
        # Fora da fila para não ficar tentando para sempre; o criador vê em Conta.
        self._despendurar(chave)
        if chave not in self._dados["bloqueados"]:
            self._dados["bloqueados"].append(chave)
        self._dados["motivos"][chave] = str(item.get("reason") or "invalid_field")
        return False

    def _guardar_substituido(self, registro):
        self._dados["substituidos"].append(
            {
                "entity": registro["entity"],
                "id": registro["id"],
                "registro": dict(registro),
                "quando": self._novo_instante(),
            }
        )
        del self._dados["substituidos"][:-_MAX_SUBSTITUIDOS]

    def restaurar_substituido(self, indice):
        """Devolve uma versão substituída como edição local nova."""
        with session_scope.lock:
            self._check()
            item = self._dados["substituidos"][indice]
            antigo = item["registro"]
            atual = self._registro(item["entity"], item["id"]) or {}
            campos = {k: v for k, v in antigo.items() if k not in ENVELOPE}
            self._dados["registros"][item["entity"]][item["id"]] = {
                "entity": item["entity"],
                "id": item["id"],
                "updated_at": self._novo_instante(atual.get("updated_at")),
                "deleted": False,
                **campos,
            }
            self._pendurar(_chave(item["entity"], item["id"]))
            del self._dados["substituidos"][indice]
            self._salvar()

    def descartar_substituido(self, indice):
        """Abandona uma versão substituída (a atual é a que fica)."""
        with session_scope.lock:
            self._check()
            del self._dados["substituidos"][indice]
            self._salvar()

    def recusados(self) -> list:
        """Registros que o servidor não aceitou, cada um com sua chave e o
        motivo informado pelo servidor."""
        with session_scope.lock:
            self._check()
            saida = []
            for chave in self._dados["bloqueados"]:
                entity, registro_id = _dividir(chave)
                registro = self._registro(entity, registro_id)
                if registro is not None:
                    saida.append(dict(registro, chave=chave, motivo=self._dados["motivos"].get(chave, "")))
            return saida

    def descartar_recusado(self, chave):
        """Apaga do aparelho um registro recusado (se ele já existia no
        servidor, vira exclusão normal e segue na fila de envio)."""
        with session_scope.lock:
            self._check()
            if chave not in self._dados["bloqueados"]:
                raise AcaoInvalida(t("Registro não está entre os recusados."))
            entity, registro_id = _dividir(chave)
            self._apagar(entity, registro_id)
            self._salvar()

    def definir_offset(self, server_time):
        """Ajusta o relógio do app pelo do servidor (recebido em qualquer resposta)."""
        servidor = _instante(normalizar_instante(server_time))
        with session_scope.lock:
            self._check()
            self._dados["offset_relogio"] = servidor.timestamp() - time.time()

    def definir_cursor(self, seq):
        with session_scope.lock:
            self._check()
            self._dados["cursor"] = int(seq)
            files.write(_arquivo(), self._dados)

    def marcar_sincronizado(self):
        with session_scope.lock:
            self._check()
            self._dados["ultimo_sync"] = self._novo_instante()
            files.write(_arquivo(), self._dados)
        from services import app_state

        app_state.set_status(pending=self.pendentes(), last_sync_at=time.time())

    def apagar_local(self):
        """Remove os dados desta conta deste aparelho (o servidor mantém os dele)."""
        with session_scope.lock:
            self._check()
            caminho = _arquivo()
            if caminho.exists():
                caminho.unlink()
            self._dados = self._estrutura({})
            self._publicar_status()
