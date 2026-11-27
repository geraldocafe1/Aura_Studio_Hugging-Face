from datetime import datetime
import os
from dotenv import load_dotenv
from gradio_client import Client
from PIL import Image

# Carrega as variáveis do arquivo .env (override=True garante uso do .env atualizado)
load_dotenv(override=True)

# Space oficial da HiDream no Hugging Face (roda sem depender de cota ZeroGPU)
SPACE_ID = "HiDream-ai/HiDream-O1-Image-Dev-2604"


def obter_token() -> str | None:
    """Busca o token do Hugging Face nas variáveis de ambiente."""
    token = os.getenv("HUGGINGFACEHUB_API_TOKEN") or os.getenv("HF_TOKEN")
    return token.strip() if token else None


def extrair_caminho_imagem(resultado) -> str:
    """Extrai o caminho do arquivo de imagem retornado pelo Gradio Client."""
    item = resultado[0] if isinstance(resultado, (tuple, list)) else resultado
    if isinstance(item, dict) and "path" in item:
        return item["path"]
    if isinstance(item, str):
        return item
    raise ValueError(f"Formato de resposta inesperado do Space: {type(resultado)}")


def gerar_imagem_com_hf() -> None:
    """Gera imagens a partir de prompts de texto usando Hugging Face Spaces (HiDream-O1)."""
    hf_token = obter_token()
    if not hf_token:
        print("ERRO: Token do Hugging Face não encontrado no arquivo .env.")
        print("Defina HUGGINGFACEHUB_API_TOKEN (ou HF_TOKEN) no arquivo .env e tente novamente.")
        return

    print(f"Conectando ao Space {SPACE_ID} no Hugging Face...")
    try:
        client = Client(SPACE_ID, token=hf_token)
    except Exception as e:
        print(f"Erro ao conectar ao Space {SPACE_ID}: {e}")
        return

    print(f"\n--- Gerador de Imagens | Hugging Face Space: {SPACE_ID} ---")
    print("--- Digite 'sair' para encerrar o programa ---\n")

    while True:
        prompt_da_imagem = input("Descreva a imagem que você quer: ").strip()

        if prompt_da_imagem.lower() in {"sair", "exit", "quit"}:
            print("Encerrando... Até logo!")
            break

        if not prompt_da_imagem:
            continue

        print("\nGerando imagem, por favor aguarde...")

        try:
            resultado = client.predict(
                prompt=prompt_da_imagem,
                seed=-1,
                use_rewrite=True,
                api_name="/text_to_image",
            )

            caminho_temp = extrair_caminho_imagem(resultado)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            image_filename = f"imagem_gerada_{timestamp}.png"

            with Image.open(caminho_temp) as img:
                img.save(image_filename, format="PNG")

            print(f"Sucesso! Imagem salva como: {image_filename}\n")

        except Exception as e:
            erro_str = str(e)
            print(f"\nErro ao gerar imagem: {e}")
            if "401" in erro_str or "Unauthorized" in erro_str:
                print("Token inválido ou expirado. Atualize HUGGINGFACEHUB_API_TOKEN no arquivo .env.")
            print()


if __name__ == "__main__":
    gerar_imagem_com_hf()
