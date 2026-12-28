import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request
from html import unescape

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
ARQUIVO_VISTOS = "vistos.json"

PAGINAS = [
    ("SportTimer", "https://www.sporttimer.com.br/"),
    ("Corrida 360 GO", "https://corrida360.com.br/corridas/go"),
    ("OXYS Crono", "https://www.oxyscrono.com.br/"),
    ("Ticket Sports", "https://www.ticketsports.com.br/"),
    ("Brasil Corrida", "https://brasilcorrida.com.br/"),
    ("Central da Corrida", "https://centraldacorrida.com.br/"),
]

PALAVRAS_IGNORADAS = [
    "login", "cadastro", "cadastre", "senha", "orcamento", "orçamento",
    "termos", "termo", "politica", "política", "privacidade", "servicos",
    "serviços", "quem somos", "contato", "sobre", "regulamento", "faq",
    "ajuda", "admin", "{{", "}}", "novo", "painel", "minhas", "dados",
    "comprovante", "cookies", "whatsapp", "instagram", "facebook", "youtube",
    "twitter", "linkedin", "javascript:", "mailto:", "tel:"
]

SIGLAS_GOIAS = ["goias", "/go", "-go", " go ", "(go)", " go-", " go/"]


def normalizar(texto):
    # Remove acentos e deixa tudo minúsculo para facilitar a comparação
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )
    return sem_acento.lower()


def carregar_municipios_goias():
    # Busca automaticamente os 246 municípios de Goiás na API oficial do IBGE
    url = "https://servicodados.ibge.gov.br/api/v1/localidades/estados/GO/municipios"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
        # Normaliza e ignora nomes muito curtos ou genéricos se necessário
        return [normalizar(m["nome"]) for m in dados if len(m["nome"]) >= 4]
    except Exception as erro:
        print(f"Aviso: não foi possível carregar API do IBGE ({erro}). Usando lista básica.")
        return ["goiania", "anapolis", "aparecida de goiania", "caldas novas", "rio verde", "firminopolis", "aloandia"]


def enviar_telegram(mensagem):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    dados = urllib.parse.urlencode(
        {"chat_id": CHAT_ID, "text": mensagem, "disable_web_page_preview": True}
    ).encode("utf-8")
    req = urllib.request.Request(url, data=dados, method="POST")
    with urllib.request.urlopen(req, timeout=20):
        pass


def carregar_vistos():
    if os.path.exists(ARQUIVO_VISTOS):
        with open(ARQUIVO_VISTOS, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def salvar_vistos(vistos):
    with open(ARQUIVO_VISTOS, "w", encoding="utf-8") as f:
        json.dump(sorted(vistos), f, ensure_ascii=False, indent=2)


def eh_de_goias(nome_site, texto_normalizado, municipios_go):
    if nome_site == "Corrida 360 GO":
        return True
    if any(sigla in texto_normalizado for sigla in SIGLAS_GOIAS):
        return True
    # Verifica se algum dos 246 municípios aparece como palavra inteira
    for cidade in municipios_go:
        if re.search(rf"\b{re.escape(cidade)}\b", texto_normalizado):
            return True
    return False


def buscar_links_corridas(nome_site, url_base, municipios_go):
    req = urllib.request.Request(url_base, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    encontrados = {}
    padrao = re.compile(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.S | re.I)
    for href, texto_bruto in padrao.findall(html):
        texto = re.sub(r"<[^>]+>", " ", texto_bruto)
        texto = re.sub(r"\s+", " ", unescape(texto)).strip()
        href_limpo = urllib.parse.urljoin(url_base, href)

        parsed = urllib.parse.urlparse(href_limpo)
        caminho = (parsed.path + " " + parsed.fragment + " " + parsed.query).lower()
        tudo = f" {caminho} {texto.lower()} "
        tudo_norm = normalizar(tudo)

        if len(texto) < 8:
            continue
        if any(p in tudo for p in PALAVRAS_IGNORADAS):
            continue

        termos_evento = ["evento", "corrida", "maratona", "run", "meia", "km", "trail", "prova", "etapa", "treinao"]
        if any(t in tudo_norm for t in termos_evento) and eh_de_goias(nome_site, tudo_norm, municipios_go):
            encontrados[href_limpo] = texto[:120]
    return encontrados


def main():
    municipios_go = carregar_municipios_goias()
    vistos = carregar_vistos()
    primeira_execucao = len(vistos) == 0
    novos = []

    for nome_site, url in PAGINAS:
        try:
            itens = buscar_links_corridas(nome_site, url, municipios_go)
            for link, titulo in itens.items():
                if link not in vistos:
                    vistos.add(link)
                    if not primeira_execucao:
                        novos.append((nome_site, titulo, link))
        except Exception as erro:
            print(f"Erro ao ler {nome_site}: {erro}")

    salvar_vistos(vistos)

    if primeira_execucao:
        enviar_telegram("Alerta de Corridas GO ativado com todos os 246 municípios de Goiás!")
    elif novos:
        for site, titulo, link in novos[:15]:
            msg = f"Nova corrida em Goiás ({site})!\n\n{titulo}\n{link}"
            enviar_telegram(msg)


if __name__ == "__main__":
    main()
