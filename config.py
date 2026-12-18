import os


def env_int(name: str, default: int, minimum: int = 0, maximum: int = 2_147_483_647) -> int:
    """Parse an integer setting without letting a typo prevent bot startup."""
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    if value < minimum or value > maximum:
        return default
    return value


def command_sync_settings(env=None) -> tuple[str, int | None]:
    """Resolve a safe command-sync target; global publication must be explicit."""
    env = os.environ if env is None else env
    mode = str(env.get("COMMAND_SYNC_MODE", "guild")).strip().lower()
    if mode == "guild":
        raw_guild_id = str(env.get("GUILD_ID", "")).strip()
        try:
            guild_id = int(raw_guild_id)
        except (TypeError, ValueError):
            raise ValueError(
                "GUILD_ID é obrigatório no modo guild. Configure o ID do servidor de teste."
            ) from None
        if guild_id <= 0 or guild_id > 9_223_372_036_854_775_807:
            raise ValueError("GUILD_ID precisa ser um identificador positivo válido.")
        return mode, guild_id
    if mode == "global":
        allowed = str(env.get("ALLOW_GLOBAL_COMMAND_SYNC", "")).strip().lower()
        if allowed not in {"1", "true", "yes", "on"}:
            raise ValueError(
                "A sincronização global está bloqueada. Defina ALLOW_GLOBAL_COMMAND_SYNC=true "
                "somente quando decidir publicar os comandos globalmente."
            )
        return mode, None
    raise ValueError("COMMAND_SYNC_MODE deve ser 'guild' ou 'global'.")


def validate_runtime_config(env=None) -> dict:
    """Validate mandatory runtime secrets and publication safeguards before connecting."""
    env = os.environ if env is None else env
    token = str(env.get("DISCORD_TOKEN", "")).strip()
    if not token or token.upper() in {
        "COLOQUE_SEU_TOKEN_AQUI",
        "TOKEN_DO_BOT",
        "TOKEN_DO_BOT_DE_TESTE",
    }:
        raise ValueError("Configure DISCORD_TOKEN com o token do aplicativo Discord.")
    raw_owner = str(env.get("BOT_OWNER_ID", "")).strip()
    try:
        owner_id = int(raw_owner)
    except (TypeError, ValueError):
        raise ValueError("Configure BOT_OWNER_ID com seu ID numérico de usuário Discord.") from None
    if owner_id <= 0 or owner_id > 9_223_372_036_854_775_807:
        raise ValueError("BOT_OWNER_ID precisa ser um identificador positivo válido.")
    sync_mode, guild_id = command_sync_settings(env)
    return {
        "token": token,
        "owner_id": owner_id,
        "sync_mode": sync_mode,
        "guild_id": guild_id,
    }
