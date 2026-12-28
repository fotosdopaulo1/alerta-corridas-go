import json
import os
import re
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


def buscar_links_corridas(url_base):
    req = urllib.request.Request(
        url_base, headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    encontrados = {}
    padrao = re.compile(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.S | re.I)
    for href, texto_bruto in padrao.findall(html):
        texto = re.sub(r"<[^>]+>", " ", texto_bruto)
        texto = re.sub(r"\s+", " ", unescape(texto)).strip()
        href_limpo = urllib.parse.urljoin(url_base, href)

        termos = ["corrida", "maratona", "run", "evento", "meia", "km", "trail"]
        if len(texto) >= 6 and any(t in (href_limpo + " " + texto).lower() for t in termos):
            encontrados[href_limpo] = texto[:120]
    return encontrados


def main():
    vistos = carregar_vistos()
    primeira_execucao = len(vistos) == 0
    novos = []

    for nome_site, url in PAGINAS:
        try:
            itens = buscar_links_corridas(url)
            for link, titulo in itens.items():
                if link not in vistos:
                    vistos.add(link)
                    if not primeira_execucao:
                        novos.append((nome_site, titulo, link))
        except Exception as erro:
            print(f"Erro ao ler {nome_site}: {erro}")

    salvar_vistos(vistos)

    if primeira_execucao:
        enviar_telegram("Alerta de Corridas GO ativado! A partir de agora vou avisar aqui quando surgir novidade.")
    elif novos:
        for site, titulo, link in novos[:15]:
            msg = f"Nova corrida encontrada ({site})!\n\n{titulo}\n{link}"
            enviar_telegram(msg)


if __name__ == "__main__":
    main()
