"""Cofre de chaves e biometria (extensão Flet — lado Python).

O decorator @control define o tipo do controle ("appfly_local_auth"),
que a extensão Dart (flutter/appfly_local_auth) registra em
createService.
"""
import flet as ft


@ft.control("appfly_local_auth")
class AppflyLocalAuth(ft.Service):

    async def storage_key(self, allow_create: bool = False) -> str:
        """Chave AES desta instalação, guardada no Keystore do aparelho."""
        result = await self._invoke_method(
            method_name="storage_key", arguments={"allow_create": allow_create})
        if not isinstance(result, str) or result.startswith("error:"):
            raise RuntimeError("Não foi possível acessar a chave protegida do aparelho.")
        return result

    async def available(self) -> bool:
        """True se o aparelho tem biometria cadastrada e utilizável."""
        try:
            r = await self._invoke_method(method_name="available")
            return r == "true"
        except Exception:
            return False

    async def authenticate(self, reason: str = "Confirmar seu acesso") -> bool:
        """Abre o leitor biométrico. True se validado pelo usuário."""
        r = await self._invoke_method(
            method_name="authenticate",
            arguments={"reason": reason},
        )
        if isinstance(r, str) and r.startswith("error:"):
            raise RuntimeError(r[6:])
        return r == "true"
