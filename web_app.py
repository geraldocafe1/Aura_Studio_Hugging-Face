from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import os
import threading
import urllib.parse
import uuid
import webbrowser

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from gradio_client import Client, handle_file
from PIL import Image
from pydantic import BaseModel
import uvicorn

# Carrega as variáveis do arquivo .env
load_dotenv(override=True)

# Todos os modelos padrão rodam SEM cota de ZeroGPU na Hugging Face
CHAT_SPACE_ID = "CohereLabs/tiny-aya"
VISION_SPACE_ID = "CohereLabs/command-a-vision"
HIDREAM_SPACE_ID = "HiDream-ai/HiDream-O1-Image-Dev-2604"

REF_MODEL_SPACES = {
    "hidream-vision": {
        "space_id": HIDREAM_SPACE_ID,
        "label": "HiDream-O1 + Visão IA",
        "uses_zerogpu": False,
    },
    "flux-kontext": {
        "space_id": "black-forest-labs/FLUX.1-Kontext-Dev",
        "label": "FLUX.1 Kontext Dev",
        "uses_zerogpu": True,
    },
    "qwen-edit": {
        "space_id": "Qwen/Qwen-Image-Edit",
        "label": "Qwen Image Edit",
        "uses_zerogpu": True,
    },
}

SYSTEM_PROMPT = (
    "Você é um assistente útil, criativo e objetivo. "
    "Responda sempre em português, a menos que o usuário peça outro idioma."
)

VISION_CHARACTER_PROMPT = (
    "Analyze ONLY the main character in this image for consistent character recreation across different scenes. "
    "Ignore the background and temporary pose. Describe in 2 concise English sentences: "
    "art style (photorealistic, 3D Pixar, anime, illustration, etc.), apparent age, gender/species, "
    "facial structure, skin tone, hair color and hairstyle, eye color, distinctive features, and typical outfit/colors."
)

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
OUTPUT_DIR = BASE_DIR / "imagens_geradas"
REF_DIR = BASE_DIR / "referencias"
META_FILE = OUTPUT_DIR / "metadata.json"

STATIC_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
REF_DIR.mkdir(exist_ok=True)

_client_cache: dict[str, Client] = {}
_chat_sessions: dict[str, Client] = {}
_vision_cache: dict[str, str] = {}
_lock = threading.Lock()
_meta_lock = threading.Lock()


def obter_token() -> str | None:
    token = os.getenv("HUGGINGFACEHUB_API_TOKEN") or os.getenv("HF_TOKEN")
    return token.strip() if token else None


def obter_client(space_id: str, cache: bool = True) -> Client:
    token = obter_token()
    if not token:
        raise RuntimeError(
            "Token do Hugging Face não encontrado no arquivo .env "
            "(defina HUGGINGFACEHUB_API_TOKEN ou HF_TOKEN)."
        )
    client_kwargs = {"token": token, "httpx_kwargs": {"timeout": 120.0}}
    if not cache:
        return Client(space_id, **client_kwargs)
    with _lock:
        if space_id not in _client_cache:
            _client_cache[space_id] = Client(space_id, **client_kwargs)
        return _client_cache[space_id]


def obter_chat_session(session_id: str) -> Client:
    with _lock:
        client = _chat_sessions.get(session_id)
    if client is None:
        client = obter_client(CHAT_SPACE_ID, cache=False)
        with _lock:
            _chat_sessions[session_id] = client
    return client


def extrair_caminho_imagem(resultado) -> str:
    item = resultado[0] if isinstance(resultado, (tuple, list)) else resultado
    if isinstance(item, dict) and item.get("path"):
        return item["path"]
    if isinstance(item, str):
        return item
    raise ValueError(f"Formato de resposta inesperado do Space: {type(resultado)}")


def formatar_erro_hf(erro: Exception) -> str:
    texto = str(erro)
    if "ZeroGPU" in texto or "quota" in texto.lower():
        return (
            "Cota diária gratuita de ZeroGPU atingida na sua conta Hugging Face. "
            "Use o motor 'HiDream + Visão' na barra lateral (não consome ZeroGPU)."
        )
    if "401" in texto or "Unauthorized" in texto:
        return "Token inválido ou expirado. Atualize HUGGINGFACEHUB_API_TOKEN no arquivo .env."
    return texto


def carregar_metadata() -> list[dict]:
    with _meta_lock:
        if META_FILE.exists():
            try:
                data = json.loads(META_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
            except Exception:
                pass
        itens = []
        for path in sorted(OUTPUT_DIR.glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True):
            itens.append(
                {
                    "filename": path.name,
                    "url": f"/images/{urllib.parse.quote(path.name)}",
                    "prompt": "Imagem gerada anteriormente",
                    "model": "HiDream-O1",
                    "used_reference": False,
                    "seed": None,
                    "created_at": datetime.fromtimestamp(path.stat().st_mtime).strftime("%d/%m %H:%M"),
                }
            )
        return itens


def salvar_item_metadata(item: dict) -> None:
    with _meta_lock:
        itens = []
        if META_FILE.exists():
            try:
                loaded = json.loads(META_FILE.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    itens = loaded
            except Exception:
                itens = []
        itens.insert(0, item)
        META_FILE.write_text(json.dumps(itens, ensure_ascii=False, indent=2), encoding="utf-8")


def remover_item_metadata(filename: str) -> None:
    with _meta_lock:
        if not META_FILE.exists():
            return
        try:
            itens = json.loads(META_FILE.read_text(encoding="utf-8"))
            if isinstance(itens, list):
                itens = [i for i in itens if i.get("filename") != filename]
                META_FILE.write_text(json.dumps(itens, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


def resolver_caminho_referencia(reference_id: str | None) -> Path | None:
    if not reference_id:
        return None
    safe_name = Path(reference_id).name
    for base in (REF_DIR, OUTPUT_DIR):
        candidato = base / safe_name
        if candidato.exists() and candidato.is_file():
            return candidato
    return None


def analisar_personagem_com_visao(ref_path: Path) -> str:
    """Usa CohereLabs/command-a-vision (sem ZeroGPU) para extrair o DNA visual do personagem."""
    cache_key = ref_path.name
    with _lock:
        if cache_key in _vision_cache:
            return _vision_cache[cache_key]

    last_err = None
    for _ in range(2):
        try:
            client = obter_client(VISION_SPACE_ID, cache=False)
            resposta = client.predict(
                message={
                    "text": VISION_CHARACTER_PROMPT,
                    "files": [handle_file(str(ref_path))],
                },
                max_new_tokens=220,
                api_name="/chat",
            )
            descricao = str(resposta).strip()
            with _lock:
                _vision_cache[cache_key] = descricao
            return descricao
        except Exception as e:
            last_err = e
    raise last_err


def gerar_com_hidream(prompt: str) -> tuple[str, int | None]:
    """Gera imagem usando HiDream-O1 (cpu-basic, sem cota de ZeroGPU), com fallback para HiDream-I1-Dev."""
    try:
        client = obter_client(HIDREAM_SPACE_ID, cache=True)
        resultado = client.predict(
            prompt=prompt,
            seed=-1,
            use_rewrite=True,
            api_name="/text_to_image",
        )
        return extrair_caminho_imagem(resultado), None
    except Exception:
        fallback_client = obter_client("HiDream-ai/HiDream-I1-Dev", cache=True)
        resultado = fallback_client.predict(
            prompt=prompt,
            aspect_ratio="1:1",
            seed=-1,
            api_name="/generate_with_status",
        )
        return extrair_caminho_imagem(resultado), None


def gerar_imagem_core(
    prompt: str,
    reference_id: str | None,
    use_reference: bool,
    character_notes: str,
    ref_model: str,
) -> dict:
    prompt_limpo = (prompt or "").strip()
    if not prompt_limpo:
        raise ValueError("Digite uma descrição para gerar a imagem.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"studio_{timestamp}_{uuid.uuid4().hex[:5]}.png"
    caminho_saida = OUTPUT_DIR / filename

    ref_path = resolver_caminho_referencia(reference_id) if use_reference else None
    used_reference = False
    seed_usada = None
    fallback_note = None

    if ref_path is not None:
        # Com uma foto ativa, nunca usar o gerador de texto puro: encaminhar para ediÃ§Ã£o com imagem.
        if ref_model == "hidream-vision":
            ref_model = "flux-kontext"
        cfg = REF_MODEL_SPACES.get(ref_model, REF_MODEL_SPACES["flux-kontext"])
        desc_extra = (character_notes or "").strip()
        used_reference = True

        if ref_model in ("flux-kontext", "qwen-edit"):
            space_id = cfg["space_id"]
            model_label = cfg["label"]
            prompt_edit = (
                "Use the uploaded reference image as the source image. Preserve the same person's identity "
                "and recognizable facial features: face shape, eyes, nose, mouth, skin tone, age, and hair. "
                "Keep the source image's visual style and realistic appearance. Change only the setting, "
                "clothing or pose needed for the requested scene; do not replace the person with a new character. "
                f"Additional appearance notes: {desc_extra or 'follow the reference image directly'}. "
                f"Requested scene: {prompt_limpo}"
            )
            try:
                client = obter_client(space_id, cache=True)
                if space_id == "Qwen/Qwen-Image-Edit":
                    resultado = client.predict(
                        image=handle_file(str(ref_path)),
                        prompt=prompt_edit,
                        seed=0,
                        randomize_seed=True,
                        true_guidance_scale=4.0,
                        num_inference_steps=30,
                        rewrite_prompt=True,
                        api_name="/infer",
                    )
                else:
                    resultado = client.predict(
                        input_image=handle_file(str(ref_path)),
                        prompt=prompt_edit,
                        seed=0,
                        randomize_seed=True,
                        guidance_scale=2.5,
                        steps=28,
                        api_name="/infer",
                    )
                caminho_temp = extrair_caminho_imagem(resultado)
                seed_usada = (
                    resultado[1]
                    if isinstance(resultado, (tuple, list)) and len(resultado) > 1
                    else None
                )
            except Exception as e:
                if "ZeroGPU" in str(e) or "quota" in str(e).lower():
                    raise RuntimeError(
                        "A cota do modelo de edição de imagem foi atingida. A geração foi interrompida "
                        "para não substituir sua foto por uma geração baseada apenas em texto."
                    ) from e
                raise
        else:
            # Padrão sem ZeroGPU: extrai/usa DNA visual do personagem + HiDream-O1
            dna = desc_extra
            if not dna:
                dna = analisar_personagem_com_visao(ref_path)
            prompt_hidream = (
                f"Consistent character in a new scene. Exact character appearance to preserve: {dna}. "
                f"Scene and action: {prompt_limpo}"
            )
            caminho_temp, seed_usada = gerar_com_hidream(prompt_hidream)
            model_label = "HiDream-O1 + Visão IA"
    else:
        prompt_final = prompt_limpo
        if (character_notes or "").strip():
            prompt_final = f"Character details: {character_notes.strip()}. Scene: {prompt_limpo}"
        caminho_temp, seed_usada = gerar_com_hidream(prompt_final)
        model_label = "HiDream-O1"

    with Image.open(caminho_temp) as img:
        img.save(caminho_saida, format="PNG")

    item = {
        "filename": filename,
        "url": f"/images/{urllib.parse.quote(filename)}",
        "prompt": prompt_limpo,
        "model": model_label,
        "used_reference": used_reference,
        "reference_id": reference_id if used_reference else None,
        "seed": seed_usada,
        "note": fallback_note,
        "created_at": datetime.now().strftime("%d/%m %H:%M"),
    }
    salvar_item_metadata(item)
    return item


# ----- FastAPI App -----
app = FastAPI(title="Aura Studio — Hugging Face AI")
app.mount("/images", StaticFiles(directory=str(OUTPUT_DIR)), name="images")
app.mount("/refs", StaticFiles(directory=str(REF_DIR)), name="refs")


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ResetRequest(BaseModel):
    session_id: str


class AnalyzeReferenceRequest(BaseModel):
    reference_id: str


class GenerateImageRequest(BaseModel):
    prompt: str
    reference_id: str | None = None
    use_reference: bool = True
    character_notes: str = ""
    ref_model: str = "flux-kontext"


@app.get("/", response_class=HTMLResponse)
def index():
    html_file = STATIC_DIR / "index.html"
    if not html_file.exists():
        raise HTTPException(status_code=500, detail="static/index.html não encontrado.")
    return HTMLResponse(html_file.read_text(encoding="utf-8"))


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "has_token": bool(obter_token()),
        "chat_model": CHAT_SPACE_ID,
        "vision_model": VISION_SPACE_ID,
        "t2i_model": HIDREAM_SPACE_ID,
        "ref_models": REF_MODEL_SPACES,
    }


@app.post("/api/chat")
def api_chat(req: ChatRequest):
    msg = req.message.strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Mensagem vazia.")
    try:
        client = obter_chat_session(req.session_id)
        resposta = client.predict(
            message=msg,
            system_prompt=SYSTEM_PROMPT,
            temperature=0.6,
            max_new_tokens=600,
            api_name="/generate",
        )
        return {"reply": str(resposta).strip(), "model": CHAT_SPACE_ID}
    except Exception as e:
        raise HTTPException(status_code=502, detail=formatar_erro_hf(e))


@app.post("/api/chat/reset")
def api_chat_reset(req: ResetRequest):
    with _lock:
        client = _chat_sessions.pop(req.session_id, None)
    if client is not None and hasattr(client, "reset_session"):
        try:
            client.reset_session()
        except Exception:
            pass
    return {"ok": True}


@app.post("/api/reference/upload")
async def api_upload_reference(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Envie um arquivo de imagem válido.")
    try:
        raw = await file.read()
        filename = f"ref_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:5]}.png"
        dest = REF_DIR / filename
        with Image.open(BytesIO(raw)) as img:
            img.convert("RGB").save(dest, format="PNG")
        return {
            "reference_id": filename,
            "url": f"/refs/{urllib.parse.quote(filename)}",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Não foi possível ler a imagem: {e}")


@app.post("/api/reference/analyze")
def api_analyze_reference(req: AnalyzeReferenceRequest):
    ref_path = resolver_caminho_referencia(req.reference_id)
    if ref_path is None:
        raise HTTPException(status_code=404, detail="Imagem de referência não encontrada.")
    try:
        dna = analisar_personagem_com_visao(ref_path)
        return {"character_dna": dna, "model": VISION_SPACE_ID}
    except Exception as e:
        raise HTTPException(status_code=502, detail=formatar_erro_hf(e))


@app.post("/api/generate-image")
def api_generate_image(req: GenerateImageRequest):
    try:
        return gerar_imagem_core(
            prompt=req.prompt,
            reference_id=req.reference_id,
            use_reference=req.use_reference,
            character_notes=req.character_notes,
            ref_model=req.ref_model,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=formatar_erro_hf(e))


@app.get("/api/gallery")
def api_gallery():
    itens = [
        item
        for item in carregar_metadata()
        if (OUTPUT_DIR / Path(item["filename"]).name).exists()
    ]
    return {"items": itens}


@app.delete("/api/gallery/{filename}")
def api_delete_gallery_item(filename: str):
    safe_name = Path(filename).name
    target = OUTPUT_DIR / safe_name
    if target.exists() and target.is_file():
        target.unlink()
    remover_item_metadata(safe_name)
    return {"ok": True}


@app.get("/api/download/{filename}")
def api_download(filename: str):
    safe_name = Path(filename).name
    target = OUTPUT_DIR / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")
    return FileResponse(str(target), media_type="image/png", filename=safe_name)


def iniciar_servidor(port: int = 7860, open_browser: bool = True) -> None:
    url = f"http://127.0.0.1:{port}"
    print(f"\n  Aura Studio (Hugging Face AI) rodando em: {url}\n")
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    if not obter_token():
        print("AVISO: HUGGINGFACEHUB_API_TOKEN não encontrado no arquivo .env.")
    iniciar_servidor(port=7860, open_browser=True)
