import os
from dotenv import load_dotenv
from gradio_client import Client

# 1. Carrega as variáveis do arquivo .env (override=True garante uso do .env atualizado)
load_dotenv(override=True)

# Space oficial da Cohere Labs no Hugging Face (não consome cota de ZeroGPU)
SPACE_ID = "CohereLabs/tiny-aya"
SYSTEM_PROMPT = "Você é um assistente útil, claro e objetivo. Responda sempre em português."


def obter_token() -> str | None:
    """Busca o token do Hugging Face nas variáveis de ambiente."""
    token = os.getenv("HUGGINGFACEHUB_API_TOKEN") or os.getenv("HF_TOKEN")
    return token.strip() if token else None


def executar_chat() -> None:
    token = obter_token()
    if not token:
        print("ERRO: Token do Hugging Face não encontrado no arquivo .env!")
        print("Defina HUGGINGFACEHUB_API_TOKEN (ou HF_TOKEN) no arquivo .env e tente novamente.")
        return

    print(f"Conectando ao Space {SPACE_ID} no Hugging Face...")
    try:
        client = Client(SPACE_ID, token=token)
    except Exception as e:
        print(f"Erro ao conectar ao Space {SPACE_ID}: {e}")
        return

    print(f"\n--- Conectado ao modelo: {SPACE_ID} ---")
    print("--- Digite 'limpar' para reiniciar a conversa ou 'sair' para encerrar ---\n")

    while True:
        try:
            pergunta = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando... Até logo!")
            break

        if pergunta.lower() in {"sair", "exit", "quit"}:
            print("Encerrando... Até logo!")
            break

        if pergunta.lower() in {"limpar", "clear", "reset"}:
            if hasattr(client, "reset_session"):
                client.reset_session()
            else:
                client = Client(SPACE_ID, token=token)
            print("Histórico da conversa limpo!\n")
            continue

        if not pergunta:
            continue

        print("IA pensando...", end="\r", flush=True)

        try:
            resposta = client.predict(
                message=pergunta,
                system_prompt=SYSTEM_PROMPT,
                temperature=0.6,
                max_new_tokens=512,
                api_name="/generate",
            )

            resposta_texto = str(resposta).strip()
            print(" " * 20, end="\r")
            print(f"IA: {resposta_texto}\n")

        except Exception as e:
            erro_str = str(e)
            print(f"\nErro ao processar: {e}")
            if "401" in erro_str or "Unauthorized" in erro_str:
                print("Token inválido ou expirado. Atualize HUGGINGFACEHUB_API_TOKEN no arquivo .env.")
            else:
                print("Confira sua conexão com a internet e tente novamente.")
            print()


if __name__ == "__main__":
    executar_chat()
