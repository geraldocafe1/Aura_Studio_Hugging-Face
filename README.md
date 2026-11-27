<div align="center">

# ✦ Aura Studio — Hugging Face AI

**Chatbot em português + Gerador de Imagens com Consistência de Personagem em uma interface web moderna.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Hugging Face](https://img.shields.io/badge/Hugging%20Face-Spaces-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)

</div>

---

## Visão Geral

O **Aura Studio** reúne em uma aplicação web dark-mode (**FastAPI + HTML/CSS/JS puro**) e em scripts de terminal independentes:

- **Chatbot em português com memória de conversa** (`CohereLabs/tiny-aya`) — rápido e **sem depender de cota de ZeroGPU**.
- **Geração de imagens em alta qualidade** (`HiDream-ai/HiDream-O1-Image-Dev-2604`, com fallback para `HiDream-ai/HiDream-I1-Dev`) — também **sem depender de ZeroGPU**.
- **Cofre de Personagem de Referência**: suba qualquer foto/ilustração (ou fixe uma imagem gerada com 1 clique). A IA de Visão (`CohereLabs/command-a-vision`) extrai automaticamente o **DNA visual do personagem** e mantém rosto, cabelo, roupas e estilo consistentes nas próximas cenas.
- **Motores opcionais com edição direta por pixels**: suporte integrado a `FLUX.1-Kontext-Dev` e `Qwen-Image-Edit`, com **fallback automático** para `HiDream-O1 + Visão IA` caso sua cota diária de ZeroGPU esteja esgotada.
- **Galeria persistente com Lightbox**: histórico salvo em `imagens_geradas/` com download em PNG, visualização em tela cheia e botão para reaproveitar qualquer arte como referência.

---

## Demonstração: Consistência de Personagem na Prática

Todas as imagens abaixo foram geradas **100% pelo próprio Aura Studio** usando o pipeline gratuito sem ZeroGPU (`HiDream-O1` + `CohereLabs/command-a-vision`):

<table>
  <tr>
    <td align="center" width="33%">
      <strong>1. Personagem de Referência</strong><br/><br/>
      <img src="docs/assets/personagem_referencia.png" alt="Personagem de Referência Kai" width="100%" /><br/>
      <sub>Personagem base gerado no estúdio (Kai) e fixado no Cofre de Personagem.</sub>
    </td>
    <td align="center" width="33%">
      <strong>2. Cena 1 — Cafeteria em Tóquio</strong><br/><br/>
      <img src="docs/assets/cena_01_cafeteria.png" alt="Cena 1 Cafeteria em Tóquio" width="100%" /><br/>
      <sub>Prompt: <em>"sitting at a cozy rainy Tokyo coffee shop by the window at dusk, holding a steaming ceramic latte cup..."</em></sub>
    </td>
    <td align="center" width="33%">
      <strong>3. Cena 2 — Laboratório de Robótica</strong><br/><br/>
      <img src="docs/assets/cena_02_laboratorio.png" alt="Cena 2 Laboratório de Robótica" width="100%" /><br/>
      <sub>Prompt: <em>"standing inside a futuristic robotics workshop examining a glowing holographic blueprint..."</em></sub>
    </td>
  </tr>
</table>

<details>
<summary><strong>Ver DNA Visual extraído automaticamente da imagem de referência</strong></summary>

Ao subir `personagem_referencia.png`, o endpoint `/api/reference/analyze` (`CohereLabs/command-a-vision`) gerou automaticamente esta descrição usada nas duas cenas acima:

> *"The character is designed in a 3D Pixar-style animation with a realistic yet slightly exaggerated appearance. He appears to be a young adult male with vibrant blue hair styled in a voluminous, spiky manner, and matching blue eyebrows. His facial structure includes a rounded face with a slight chin dimple, large expressive brown eyes behind round golden-rimmed glasses, and a small, friendly smile. The character's skin tone is fair, and he has a youthful, energetic look. He is typically dressed in a mustard yellow jacket adorned with various colorful patches, suggesting a scout or explorer theme, over a plain white t-shirt. The outfit is completed with a brown backpack, indicating readiness for adventure or travel."*

</details>

---

## Arquitetura & Modelos Utilizados

| Função | Space / Modelo na Hugging Face | Usa ZeroGPU? |
|---|---|---|
| **Chatbot** | `CohereLabs/tiny-aya` | Não (gratuito sem cota ZeroGPU) |
| **Análise de Personagem (Visão IA)** | `CohereLabs/command-a-vision` | Não (gratuito sem cota ZeroGPU) |
| **Geração de Imagem (Padrão)** | `HiDream-ai/HiDream-O1-Image-Dev-2604` *(fallback: `HiDream-I1-Dev`)* | Não (gratuito sem cota ZeroGPU) |
| **Edição Pixel-a-Pixel (Opcional)** | `black-forest-labs/FLUX.1-Kontext-Dev` / `Qwen/Qwen-Image-Edit` | Sim *(com fallback automático)* |

---

## Como Instalar

### Pré-requisitos
- **Python 3.10+** instalado
- Conta gratuita na [Hugging Face](https://huggingface.co/) e um **Access Token**

### 1. Clone o repositório
```bash
git clone https://github.com/geraldocafe1/Aura_Studio_Hugging-Face.git
cd Aura_Studio_Hugging-Face
```

### 2. Crie e ative o ambiente virtual

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instale as dependências
```bash
pip install -r requirements.txt
```

### 4. Configure seu token da Hugging Face
1. Acesse https://huggingface.co/settings/tokens e crie um novo token (pode ser **Read** ou **Fine-grained**).
2. Copie o arquivo de exemplo `.env.example` para `.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**
```bash
cp .env.example .env
```

3. Abra o arquivo `.env` e coloque seu token real (sem aspas e sem espaços):
```env
HUGGINGFACEHUB_API_TOKEN=hf_seu_token_real_aqui
```

---

## Como Executar e Testar

### 1. Interface Web Completa — Aura Studio (Recomendado)
```powershell
python web_app.py
```
O navegador abrirá automaticamente em **http://127.0.0.1:7860**.

#### Passo a passo para testar o modo Personagem de Referência:
1. **Converse no Chat**: digite qualquer pergunta no campo inferior (modo **Chat**) ou peça ideias de prompts para o seu personagem.
2. **Defina um Personagem de Referência** (2 formas):
   - **Subindo uma imagem**: arraste uma foto ou ilustração para o card **Personagem de Referência** na barra lateral esquerda (você pode testar usando a própria imagem `docs/assets/personagem_referencia.png`!).
   - **Gerando do zero**: alterne o composer para **Gerar Imagem**, crie um personagem e clique em **✦ Usar como personagem** no card da imagem gerada.
3. **Extração automática do DNA Visual**: aguarde 2–4 segundos enquanto o `CohereLabs/command-a-vision` preenche automaticamente o campo **DNA visual do personagem** (você pode editar ou adicionar detalhes extras como cor da roupa ou estilo!).
4. **Gere novas cenas consistentes**:
   - Mantenha o switch **Seguir personagem** ativado e o motor **✦ HiDream-O1 + Visão (Sem ZeroGPU)** selecionado.
   - No modo **Gerar Imagem** (ou digitando `/imagem <cena>` direto no chat), descreva novas situações — por exemplo:
     - `sitting at a cozy rainy Tokyo coffee shop at night holding a latte`
     - `exploring an ancient glowing crystal cave holding a lantern`
     - `riding a futuristic hoverboard through a neon city at sunset`
5. **Explore a Galeria**: clique em **Galeria** na barra lateral para ampliar em tela cheia, baixar o PNG, excluir ou fixar qualquer imagem antiga como nova referência.

---

### 2. Scripts de Terminal (CLI)

Se preferir testar apenas o chat ou apenas a geração de imagens no terminal:

- **Chatbot no terminal:**
  ```powershell
  python app.py
  ```
  *(Digite `limpar` para reiniciar a conversa ou `sair` para encerrar.)*

- **Gerador de imagens no terminal:**
  ```powershell
  python gerar_imagem.py
  ```
  *(Salva cada imagem gerada como `imagem_gerada_AAAAMMDD_HHMMSS.png` na pasta atual.)*

---

## Estrutura do Projeto

```text
Aura_Studio_Hugging-Face/
├── web_app.py                 # Backend FastAPI + integração com Spaces da Hugging Face
├── static/
│   └── index.html             # Interface web moderna (Aura Studio)
├── app.py                     # Chatbot via terminal (CohereLabs/tiny-aya)
├── gerar_imagem.py            # Gerador de imagens via terminal (HiDream-O1)
├── requirements.txt           # Dependências Python
├── .env.example               # Modelo de configuração do token HF
├── .gitignore                 # Ignora .env, .venv e imagens locais do usuário
└── docs/
    └── assets/                # Imagens demonstrativas geradas para o README
        ├── personagem_referencia.png
        ├── cena_01_cafeteria.png
        └── cena_02_laboratorio.png
```

---

## Dicas & Solução de Problemas

- **Erro `401 Unauthorized`**: confira se o token no arquivo `.env` está correto, sem aspas, e válido em https://huggingface.co/settings/tokens.
- **Prompts em inglês**: os modelos de imagem (`HiDream-O1`, `FLUX`, `Qwen`) entendem português, mas prompts descritivos em inglês costumam entregar detalhes visuais ainda mais precisos. Você pode pedir no próprio chatbot do Aura Studio: *"Traduza e melhore este prompt para geração de imagem em inglês"*.
- **Segurança**: o arquivo `.env` está listado no `.gitignore` para impedir que seu token pessoal seja enviado acidentalmente para o GitHub.
