#!/usr/bin/env python3
"""Gera o site estático do cardápio do Espetô em dist/.

Lê data/*.json (conteúdo) e src/ (CSS, JS e imagens). Só usa a biblioteca padrão.
Uso: python3 build.py
"""
import hashlib
import html
import json
import shutil
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DATA, SRC, DIST = RAIZ / "data", RAIZ / "src", RAIZ / "dist"


def carregar(nome):
    return json.loads((DATA / nome).read_text(encoding="utf-8"))


MENU = carregar("menu.json")
PROMOS = carregar("promos.json")
CASA = carregar("casa.json")
SITE = CASA.get("site", "https://vemproespeto.com.br").rstrip("/")   # endereço oficial: canonical e sitemap
GUIA = carregar("guia.json")
PONTOS = carregar("pontos.json")
DESTAQUES = [d for d in carregar("destaques.json")["destaques"] if d["ativo"]]

CATS = MENU["categorias"]
CAT = {c["id"]: c for c in CATS}
ITENS = [i for i in MENU["itens"] if i["visivel"]]
ITEM = {i["id"]: i for i in ITENS}


def E(texto):
    return html.escape(str(texto), quote=True)


def norm(texto):
    sem_acento = unicodedata.normalize("NFD", texto or "")
    return "".join(ch for ch in sem_acento if unicodedata.category(ch) != "Mn").lower()


def preco(centavos):
    reais, cent = divmod(centavos, 100)
    return f"{reais}" if cent == 0 else f"{reais},{cent:02d}"


def preco_texto(item):
    if item["variantes"]:
        return " / ".join(preco(v["preco_centavos"]) for v in item["variantes"])
    return preco(item["preco_centavos"])


def hash_arquivo(caminho):
    return hashlib.md5(caminho.read_bytes()).hexdigest()[:8]


def url_item(item):
    return f"/cardapio/{item['categoria']}/#{item['id']}"


# ---------------------------------------------------------------- promoções
def no_ar(p):
    """Promoção da semana ativa. As ofertas especiais vão todas juntas num card só (ESPECIAL)."""
    return p["tipo"] != "eventual" and p["ativa"]


# Card especial ("especial" em promos.json): ligado para uma noite, vale até o bar fechar; as ofertas marcadas
# "no card" aparecem juntas nele e acabam juntas. Sem nenhuma oferta, não há card.
ESPECIAL = PROMOS.get("especial") or {}
LINHAS = [p for p in PROMOS["promocoes"] if p["tipo"] == "eventual" and p["ativa"]]
CARD_LIGADO = bool(ESPECIAL.get("inicio") and ESPECIAL.get("fim") and LINHAS)


def oferta_txt(p):
    """Chopp 300 ml por R$ 9,90 / Caipirinha de limão em dobro"""
    return f"{p['oferta']}{' por' if p['destaque'].startswith('R$') else ''} {p['destaque']}"


PROMO_DO_ITEM = {}  # item_id -> [(promo_id, variante, selo)]
for p in PROMOS["promocoes"]:
    if not no_ar(p):
        continue
    for ref in p["itens"]:
        PROMO_DO_ITEM.setdefault(ref["item"], []).append((p["id"], ref.get("variante"), p["selo_item"]))
if CARD_LIGADO:
    for p in LINHAS:
        for ref in p["itens"]:
            PROMO_DO_ITEM.setdefault(ref["item"], []).append(("especial", ref.get("variante"), p["selo_item"]))

def promo_js(p):
    """O que o site.js precisa para decidir, na hora, se a promoção vale e em que ordem aparece."""
    d = {"id": p["id"], "tipo": p["tipo"], "titulo": p["titulo"], "oferta": p["oferta"], "destaque": p["destaque"],
         "dia": p["dia_semana"], "fim": p["hora_fim"]}
    if p.get("prorrogada"):  # "estender até 22h", só naquela noite
        d["prorrogada"] = p["prorrogada"]
    return d


def especial_js():
    """O card especial inteiro, como uma promoção só: começo e fim em horário de Brasília."""
    return {"id": "especial", "tipo": "eventual", "titulo": ESPECIAL.get("titulo") or "Oferta especial",
            "texto": " e ".join(oferta_txt(p) for p in LINHAS),
            "inicio_em": ESPECIAL["inicio"], "fim_em": ESPECIAL["fim"]}


DADOS_JS = {
    "virada": CASA["virada_do_dia"],
    "horarios": CASA["horarios"],
    "promos": ([especial_js()] if CARD_LIGADO else []) + [promo_js(p) for p in PROMOS["promocoes"] if no_ar(p)],
}

# ---------------------------------------------------------------- ícones
IC_MENU = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M3 12h18M3 18h18"/></svg>'
IC_SHARE = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5"/>'
            '<path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>')
IC_INSTA = ('<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/>'
            '<circle cx="12" cy="12" r="4.2"/><circle cx="17.4" cy="6.6" r="1" class="cheio"/></svg>')
IC_CASA = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11l9-8 9 8"/>'
           '<path d="M5 9.5V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V9.5"/></svg>')
IMG_PADRAO = "/img/placeholder.svg"
EXIBICAO = CASA["exibicao_itens"]


def foto_cat(c):
    return f"/{c['imagem']}" if c.get("imagem") else IMG_PADRAO


def foto_item(it):
    """Foto do item; sem foto, usa a da categoria; sem esta, a imagem genérica."""
    return f"/{it['foto']}" if it.get("foto") else foto_cat(CAT[it["categoria"]])


def tem_foto_real(c):
    return bool(c.get("imagem")) and "placeholder" not in c["imagem"]


def svg_ponto(cor, tamanho=64):
    alto = round(tamanho * 0.62)
    return (f'<svg class="ponto-svg" viewBox="0 0 64 40" width="{tamanho}" height="{alto}" aria-hidden="true">'
            '<rect x="1" y="1" width="62" height="38" rx="15" fill="#5A2E1B"/>'
            '<rect x="5" y="5" width="54" height="30" rx="12" fill="#8C5A44"/>'
            f'<rect x="10" y="10" width="44" height="20" rx="9" fill="{cor}"/></svg>')


# ---------------------------------------------------------------- moldura comum
def letreiro_html():
    msgs = ['<a class="letreiro-msg ativa" href="/" data-promo-msg><span aria-hidden="true">★ </span>Promoções da semana</a>']
    for m in CASA["letreiro_fixo"]:
        if m.get("link"):
            msgs.append(f'<a class="letreiro-msg" href="{E(m["link"])}">{E(m["texto"])}</a>')
        else:
            msgs.append(f'<span class="letreiro-msg">{E(m["texto"])}</span>')
    return (
        '<div class="letreiro" role="region" aria-label="Avisos">'
        '<div class="letreiro-janela"><div class="letreiro-faixa">' + "".join(msgs) + "</div></div></div>"
    )


def rodape_html():
    L = CASA["links"]
    return f"""
<footer class="rodape">
  <div class="rodape-arcos" aria-hidden="true"></div>
  <p class="rodape-idade">{E(CASA['aviso_idade'])}</p>
  <a class="rodape-oferecimento" href="{E(L['todentrouai'])}" target="_blank" rel="noopener" data-umami-event="todentrouai">
    <span>Um oferecimento<strong>Tô Dentro Uai</strong></span>
    <img src="/img/todentrouai.webp" alt="" width="274" height="258" loading="lazy">
  </a>
</footer>"""


def menu_html():
    L, W = CASA["links"], CASA["wifi"]
    grupos = []
    for grupo, titulo in (("comer", "Para comer"), ("beber", "Para beber")):
        links = "".join(f'<li><a href="/cardapio/{c["id"]}/">{E(c["nome"])}</a></li>'
                        for c in CATS if c["grupo"] == grupo)
        grupos.append(f'<h2 class="gaveta-grupo">{titulo}</h2><ul class="gaveta-cats">{links}</ul>')
    return f"""
<dialog class="gaveta" id="menu" aria-label="Menu">
  <div class="gaveta-corpo">
    <div class="gaveta-topo">
      <span aria-hidden="true"></span>
      <span class="gaveta-logo"><img src="/img/logo.webp" alt="Espetô" width="150" height="69"></span>
      <button class="fechar" type="button" data-fechar aria-label="Fechar menu">✕</button>
    </div>
    <nav aria-label="Principal">
      <div class="gaveta-wifi">
        <h2 class="gaveta-wifi-t"><span aria-hidden="true">📶 </span>Wi-Fi</h2>
        <p>Rede: <strong>{E(W['rede'])}</strong></p>
        <p>Senha: <strong class="senha">{E(W['senha'])}</strong></p>
        <button class="botao botao-pequeno" type="button" data-copiar="{E(W['senha'])}" data-umami-event="copiar-wifi">Copiar senha</button>
      </div>
      {''.join(grupos)}
      <ul class="gaveta-principal gaveta-fim">
        <li><button class="gaveta-acao" id="compartilhar" type="button" ><span class="gaveta-ic gaveta-ic-share">{IC_SHARE}</span> Compartilhar o cardápio</button></li>
        <li><a class="gaveta-acao" href="{E(L['avaliar_google'])}" target="_blank" rel="noopener" data-umami-event="avaliar-menu"><span class="gaveta-ic"><img src="/img/google.webp" alt="" width="94" height="96"></span> <span>Avalie o Espetô<span class="sr-only"> no Google</span></span></a></li>
        <li><a class="gaveta-acao" href="{E(L['instagram'])}" target="_blank" rel="noopener" data-umami-event="instagram-menu"><span class="gaveta-ic gaveta-ic-insta">{IC_INSTA}</span> <span><span class="sr-only">Instagram </span>@vemproespeto</span></a></li>
      </ul>
    </nav>
  </div>
</dialog>"""


def lembrete_html():
    L = CASA["links"]
    return f"""
<div class="lembrete" id="lembrete" hidden role="region" aria-label="Avalie o Espetô">
  <p class="lembrete-texto"
     data-normal="Curtindo a noite no Espetô? Avalie a gente no Google ★"
     data-volta="Que bom te ver de novo! Conta no Google como foi da última vez ★"></p>
  <div class="lembrete-botoes">
    <a class="botao" id="lembrete-avaliar" href="{E(L['avaliar_google'])}" target="_blank" rel="noopener" data-umami-event="avaliar-lembrete">Avaliar</a>
    <button class="botao-sec" id="lembrete-nao" type="button">Agora não</button>
  </div>
</div>"""


def metricas_html():
    """Umami (sem cookies), só no domínio oficial: testes no computador e no onrender não contam.
    A mesa do QR (?mesa=12) fica guardada na aba e vai junto em cada evento e na sessão (site.js).
    exclude-hash: abrir a ficha de um produto (#id) não conta como outra página; a ficha tem evento próprio."""
    u = CASA.get("umami") or {}
    if not (u.get("script") and u.get("website_id")):
        return ""
    dominio = SITE.split("://", 1)[-1]
    return (
        "<script>(function(){try{var m=new URLSearchParams(location.search).get('mesa');"
        "if(m&&/^[0-9]{1,3}$/.test(m))sessionStorage.setItem('espeto.mesa',m)}catch(e){}})();"
        "window.espetoAntesDeEnviar=function(tipo,p){try{var m=sessionStorage.getItem('espeto.mesa');"
        "if(m&&tipo==='event'&&p&&p.name){p.data=Object.assign({},p.data,{mesa:m})}}catch(e){}return p};</script>\n"
        f'<script defer src="{E(u["script"])}" data-website-id="{E(u["website_id"])}" '
        f'data-domains="{E(dominio)}" data-exclude-hash="true" data-before-send="espetoAntesDeEnviar"></script>'
    )


def pagina(*, titulo, corpo, chave, caminho, letreiro=True, extra=""):
    dados = json.dumps(DADOS_JS, ensure_ascii=False).replace("</", "<\\/")
    modo_js = ""
    if EXIBICAO["alternador"]:
        modo_js = ("<script>try{var m=new URLSearchParams(location.search).get('modo')||localStorage.getItem('espeto.modo');"
                   "if(m==='fotos'||m==='lista')document.documentElement.dataset.modo=m}catch(e){}</script>")
    return f"""<!DOCTYPE html>
<html lang="pt-BR" data-modo="{EXIBICAO['padrao']}">
<head>
<meta charset="utf-8">
{modo_js}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(titulo)}</title>
<meta name="description" content="Cardápio do Espetô · Espetinhos &amp; Cervejas · Savassi, Belo Horizonte">
<meta name="theme-color" content="#114D3D">
{'' if CASA.get('indexar_no_google') else '<meta name="robots" content="noindex">'}
<link rel="canonical" href="{E(SITE + caminho)}">
<link rel="icon" href="/img/logo.webp">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Alegreya+Sans:ital,wght@0,400;0,500;0,700;1,400;1,500;1,700&amp;family=Bebas+Neue&amp;family=Playfair+Display:wght@700&amp;family=Poppins:ital,wght@0,600;0,700;1,700&amp;display=swap">
<link rel="stylesheet" href="/css/site.css?v={V_CSS}">
{metricas_html()}
</head>
<body data-pagina="{chave}">
<a class="pular" href="#conteudo">Pular para o conteúdo</a>
<header class="topo">
  <button class="topo-btn" id="abrir-menu" type="button" aria-label="Abrir menu" aria-controls="menu" aria-expanded="false">{IC_MENU}</button>
  <span class="topo-logo"><img src="/img/logo.webp" alt="Espetô · Espetinhos &amp; Cervejas" width="104" height="48"></span>
  {'<span aria-hidden="true"></span>' if chave == 'inicio' else f'<a class="topo-btn" href="/" aria-label="Início" data-umami-event="inicio-topo">{IC_CASA}</a>'}
</header>
{letreiro_html() if letreiro else ''}
<main id="conteudo">
{corpo}
</main>
{rodape_html()}
{menu_html()}
{lembrete_html()}
{extra}
<script type="application/json" id="dados">{dados}</script>
<script src="/js/site.js?v={V_JS}" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------- pontos da carne (Início e categorias com carne)
def pontos_html(id_attr=None, classe=""):
    mini = "".join(svg_ponto(p["cor"], 34) for p in PONTOS["pontos"])
    lista = "".join(f"""
        <li>{svg_ponto(p['cor'])}<div><strong>{E(p['pt'])}</strong> <span class="en" lang="en">{E(p['en'])}</span>
        <small>{E(p['explica_pt'])} · <span lang="en">{E(p['explica_en'])}</span></small></div></li>""" for p in PONTOS["pontos"])
    ident = f' id="{id_attr}"' if id_attr else ""
    return f"""
<details class="cartao pontos {classe}"{ident}>
  <summary data-umami-event="pontos-carne">
    <span class="pontos-titulo"><span aria-hidden="true">🥩 </span>{E(PONTOS['titulo_pt'])}</span>
    <span class="pontos-sub" lang="en">{E(PONTOS['titulo_en'])}</span>
    <span class="pontos-mini" aria-hidden="true">{mini}</span>
    <span class="ver">ver pontos</span>
  </summary>
  <ol class="pontos-lista">{lista}
  </ol>
  <p class="pontos-mostre">Diga o ponto ao fazer o pedido · <span lang="en">Tell the waiter when you order</span></p>
</details>"""


def couvert_html():
    # "Sem couvert! Boa música é com a gente." -> primeira frase em destaque
    texto = CASA["aviso_couvert"]
    cabeca, _, resto = texto.partition("! ")
    if resto:
        return f'<p class="casa-couvert"><strong>{E(cabeca)}!</strong> {E(resto)}</p>'
    return f'<p class="casa-couvert"><strong>{E(texto)}</strong></p>'


def destaques_html():
    """Cards de evento (ex.: jogo ao vivo). O JS esconde os que já passaram (campo "ate")."""
    if not DESTAQUES:
        return ""
    cards = []
    for d in DESTAQUES:
        img = f'<img src="/{E(d["imagem"])}" alt="{E(d["alt"])}" width="1220" height="476">'
        if d.get("link"):
            img = f'<a href="{E(d["link"])}">{img}</a>'
        cards.append(f'<div class="destaque" data-ate="{E(d["ate"])}">{img}</div>')
    return '<section class="destaques" aria-label="Eventos">' + "".join(cards) + "</section>\n"


def fundo(rel):
    return f' style="--foto: url(/{E(rel)})"'


# ---------------------------------------------------------------- Início


def hora_txt(hhmm):
    """21:00 -> 21h; 22:30 -> 22h30; 24:00 -> meia-noite; 25:00 -> 1h."""
    h, m = map(int, hhmm.split(":"))
    if (h * 60 + m) % (24 * 60) == 0:  # 24:00 e 00:00
        return "meia-noite"
    return f"{h % 24}h" + (f"{m:02d}" if m else "")


def card_especial():
    """Um card só com todas as ofertas especiais ligadas; acabam juntas quando o bar fecha."""
    if not CARD_LIGADO:
        return ""
    # ligado para uma noite só; depois do fim o card some, então "só hoje" está sempre certo
    fim = ESPECIAL["fim"][11:16]
    ofertas = "".join(
        f"<li>{E(p['oferta'])}{' por' if p['destaque'].startswith('R$') else ''} <strong>{E(p['destaque'])}</strong></li>"
        for p in LINHAS)
    regras = "".join(f"<li>{E(r)}</li>" for r in ESPECIAL.get("regras", []))
    detalhes = (f'\n      <details class="promo-regras"><summary data-umami-event="ver-regras">{E(PROMOS["rotulo_regras"])}</summary>'
                f'<ul>{regras}</ul></details>') if regras else ""
    return f"""
    <article class="promo promo-especial" data-promo="especial"><p class="promo-faixa">Por tempo limitado</p>
      <div class="promo-topo"><h3 class="promo-dia">{E(ESPECIAL.get('titulo') or 'Oferta especial')}</h3><span class="promo-hoje" hidden>Hoje</span></div>
      <ul class="promo-especial-lista">{ofertas}</ul>
      <p class="promo-hora"><span class="sem-quebra">Só hoje,</span> <span class="sem-quebra">até {E(hora_txt(fim))}</span></p>
      <p class="promo-relogio" hidden></p>{detalhes}
    </article>"""


def pagina_inicio():
    rotulo = E(PROMOS["rotulo_regras"])
    # o card especial primeiro (o site.js reordena na hora e esconde o que já acabou)
    cards = [card_especial()]
    for p in (p for p in PROMOS["promocoes"] if no_ar(p)):
        regras = "".join(f"<li>{E(r)}</li>" for r in p["regras"])
        cards.append(f"""
    <article class="promo" data-promo="{p['id']}">
      <div class="promo-topo"><h3 class="promo-dia">{E(p['titulo'])}</h3><span class="promo-hoje" hidden>Hoje</span></div>
      <p class="promo-oferta">{E(p['oferta'])}{' por' if p['destaque'].startswith('R$') else ''} <strong>{E(p['destaque'])}</strong></p>
      <p class="promo-hora">{E("até " + hora_txt(p["hora_fim"]))}</p>
      <p class="promo-relogio" hidden></p>
      <details class="promo-regras"><summary data-umami-event="ver-regras">{rotulo}</summary><ul>{regras}</ul></details>
    </article>""")

    F = CASA["fotos"]
    W = CASA["whatsapp"]
    if W["numero"]:
        from urllib.parse import quote
        wpp = f'href="https://wa.me/{E(W["numero"])}?text={E(quote(W["mensagem"]))}" target="_blank" rel="noopener"'
    else:
        wpp = 'href="#" data-pendente="O número do WhatsApp ainda não foi cadastrado (versão de validação)."'

    corpo = f"""
<h1 class="sr-only">Espetô · Espetinhos &amp; Cervejas</h1>
<section class="inicio-abre com-foto"{fundo(F['inicio'])}>
  <a class="botao botao-grande" href="/cardapio/">Ver cardápio <span aria-hidden="true">→</span></a>
</section>

{destaques_html()}
<section class="promos" aria-labelledby="t-promos">
  <h2 class="titulo-secao titulo-compacto" id="t-promos">Promoções da semana</h2>
  <div class="promos-lista" id="promos-lista">{''.join(cards)}
  </div>
</section>

<a class="barra-guia" href="/guia/" data-umami-event="guia-inicio">
  <span lang="en">No Portuguese?</span> <strong lang="en">We got you!</strong> <span aria-hidden="true">→</span>
</a>

{pontos_html("pontos")}

<section class="cartao reservas com-foto"{fundo(F['aniversario'])} aria-labelledby="t-reservas">
  <h2 id="t-reservas"><span aria-hidden="true">🎂 </span>Vai soprar velinha? <span class="quebra">Que seja no Espetô!</span></h2>
  <p>Descubra os mimos para aniversários ou confraternizações.</p>
  <a class="botao botao-verde" {wpp} data-umami-event="whatsapp-reservas"><span aria-hidden="true">💬</span> Falar no WhatsApp</a>
</section>

<section class="casa com-foto"{fundo(F['endereco'])} id="casa" aria-label="Endereço">
  <p class="casa-endereco"><span aria-hidden="true">📍</span> <a href="{E(CASA['endereco']['mapa'])}" target="_blank" rel="noopener">{E(CASA['endereco']['texto'])}</a></p>
  {couvert_html() if not CASA['couvert'] else ''}
</section>
"""
    return pagina(titulo="Espetô · Espetinhos & Cervejas", corpo=corpo, chave="inicio", caminho="/")


# ---------------------------------------------------------------- Cardápio (grade)
def pagina_cardapio():
    grades = []
    for grupo, titulo in (("comer", "Para comer"), ("beber", "Para beber")):
        cartoes = "".join(f"""
      <li><a class="cartao-cat" href="/cardapio/{c['id']}/">{E(c['nome'])}</a></li>""" for c in CATS if c["grupo"] == grupo)
        grades.append(f'<h2 class="titulo-secao titulo-menor">{titulo}</h2><ul class="grade">{cartoes}\n    </ul>')
    corpo = f"""
<h1 class="sr-only">Cardápio</h1>
<div class="busca">
  <label class="busca-campo">
    <span class="sr-only">Buscar no cardápio</span>
    <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>
    <input type="search" id="busca" placeholder="Buscar no cardápio…" autocomplete="off" enterkeyhint="search">
  </label>
  <div class="filtros" role="group" aria-label="Filtros">
    <button class="filtro" type="button" data-filtro="sem_carne" aria-pressed="false">Vegetariano</button>
    <button class="filtro" type="button" data-filtro="sem_gluten" aria-pressed="false">Sem glúten</button>
    <button class="filtro" type="button" data-filtro="sem_alcool" aria-pressed="false">Sem álcool</button>
  </div>
</div>
<p class="aviso"><span aria-hidden="true">ⓘ </span>{E(CASA['aviso_disponibilidade'])}</p>
<div class="resultados" id="resultados" hidden aria-live="polite"></div>
<div id="grade">
  {''.join(grades)}
</div>
"""
    return pagina(titulo="Cardápio · Espetô", corpo=corpo, chave="cardapio", caminho="/cardapio/")


# ---------------------------------------------------------------- Categoria
def selo_promo_html(item_id, variante=None):
    out = []
    for pid, var, selo in PROMO_DO_ITEM.get(item_id, []):
        if var == variante:
            out.append(f'<span class="selo-promo" data-promo="{pid}" hidden><span aria-hidden="true">★ </span>{E(selo)}</span>')
    return "".join(out)


def linha_preco(nome_html, preco_html, classe="item-linha"):
    return (f'<span class="{classe}"><span class="item-nome">{nome_html}</span>'
            f'<span class="item-pontilhado" aria-hidden="true"></span><span class="item-preco"><span class="sr-only">R$ </span>{preco_html}</span></span>')


def disponivel(it):
    """Com "ativo_pdv": false, o item continua no cardápio como "Não disponível", sem dizer o motivo."""
    return it.get("ativo_pdv") is not False


def item_lista_html(it):
    partes = []
    tem = disponivel(it)
    if it["variantes"]:
        partes.append(f'<span class="item-linha"><span class="item-nome">{E(it["nome"])}</span></span>')
        for v in it["variantes"]:
            partes.append(linha_preco(E(v["rotulo"]), preco(v["preco_centavos"]), "item-variante"))
            if tem:
                partes.append(selo_promo_html(it["id"], v["id"]))
    else:
        partes.append(linha_preco(E(it["nome"]), preco(it["preco_centavos"])))
    if not tem:
        partes.append('<span class="item-indisponivel">Não disponível</span>')
    if it["descricao"]:
        partes.append(f'<span class="item-desc">{E(it["descricao"])}</span>')
    if len(it["opcoes"]) >= 6:
        partes.append('<ul class="item-opcoes-lista">' + "".join(f'<li>{E(o["nome"])}</li>' for o in it["opcoes"]) + "</ul>")
    elif it["opcoes"]:
        partes.append(f'<span class="item-opcoes">{" · ".join(E(o["nome"]) for o in it["opcoes"])}</span>')
    if tem:
        partes.append(selo_promo_html(it["id"]))
    classe = "item" if tem else "item indisponivel"
    return f'<li class="{classe}" id="{it["id"]}">' + "".join(partes) + "</li>"


def sub_header(s):
    if not s["nome"]:
        return ""
    if s["estilo"] == "especial":
        return f'<h2 class="sub-especial"><span aria-hidden="true">★</span> {E(s["nome"])}</h2>'
    if s["estilo"] == "pincel":
        return f'<h2 class="sub-pincel"><span class="pincel">{E(s["nome"])}</span></h2>'
    if s["estilo"] == "serif":
        return f'<h2 class="sub-serif">{E(s["nome"])}</h2>'
    return f'<h2 class="sub-vermelho">{E(s["nome"])}</h2>'


def pagina_categoria(c):
    emprestados = [i for i in ITENS if any(t.split("/")[0] == c["id"] for t in i["tambem_em"])]

    def itens_da(sub_id):
        proprios = [i for i in ITENS if i["categoria"] == c["id"] and i["subcategoria"] == sub_id]
        extra = [i for i in emprestados
                 if any(t == f'{c["id"]}/{sub_id}' or (sub_id is None and t == c["id"]) for t in i["tambem_em"])]
        return sorted(proprios, key=lambda i: i["ordem"]) + extra

    blocos = []
    soltos = itens_da(None)
    if soltos:
        blocos.append('<ul class="itens">' + "".join(map(item_lista_html, soltos)) + "</ul>")
    for s in sorted(c["subcategorias"], key=lambda s: s["ordem"]):
        lst = itens_da(s["id"])
        if not lst:
            continue
        classe = f' bloco-{s["bloco"]}' if s["bloco"] else ""
        blocos.append(f'<section class="sub{classe}">{sub_header(s)}<ul class="itens">'
                      + "".join(map(item_lista_html, lst)) + "</ul></section>")

    chips = "".join(
        f'<a href="/cardapio/{x["id"]}/"{" aria-current=page" if x["id"] == c["id"] else ""}>{E(x["nome"])}</a>' for x in CATS)
    cab = []
    if c.get("rotulo"):
        cab.append(f'<p class="cat-rotulo"><span class="pincel">{E(c["rotulo"])}</span></p>')
    if c.get("titulo_texto"):
        cab.append(f'<p class="cat-titulo-texto">{E(c["titulo_texto"])}</p>')
    if c.get("texto_abertura"):
        cab.append(f'<p class="cat-texto">{E(c["texto_abertura"])}</p>')
    if c.get("nota"):
        cab.append(f'<p class="cat-nota">{E(c["nota"])}</p>')
    if c.get("acompanha"):
        celulas = "".join(f"<li>{E(a)}</li>" for a in c["acompanha"])
        cab.append(f'<div class="acompanha"><h2 class="acompanha-t">Acompanha</h2>'
                   f'<ul class="acompanha-lista n{len(c["acompanha"])}">{celulas}</ul></div>')
    if c.get("lembrete_ponto"):
        cab.append(pontos_html(classe="pontos-cat"))
    bloco_cat = f' bloco-{c["bloco"]}' if c.get("bloco") else ""
    alternador = ""
    if EXIBICAO["alternador"]:
        alternador = ('<div class="modo" role="group" aria-label="Como mostrar os itens">'
                      '<button type="button" data-modo="fotos">▦ Fotos</button>'
                      '<button type="button" data-modo="lista">☰ Lista</button></div>')
    corpo = f"""
<nav class="cats-barra" aria-label="Categorias">
  <a class="cats-voltar" href="/cardapio/"><span aria-hidden="true">← </span>Cardápio</a>
  <div class="cats-chips">{chips}</div>
</nav>
<div class="categoria{bloco_cat}">
  <h1 class="titulo-secao">{E(c['nome'])}</h1>
  {alternador}
  {''.join(cab)}
  {''.join(blocos)}
</div>
<p class="aviso"><span aria-hidden="true">ⓘ </span>{E(CASA['aviso_disponibilidade'])}</p>
"""
    return pagina(titulo=f"{c['nome']} · Cardápio · Espetô", corpo=corpo, chave="categoria", caminho=f"/cardapio/{c['id']}/")


# ---------------------------------------------------------------- Guia
def pagina_guia():
    secoes = []
    termo = {t["id"]: t for t in GUIA["termos"]}
    for s in GUIA["secoes"]:
        ids = GUIA["no_guia"].get(s["id"], [])
        if not ids:
            continue
        lis = []
        for t in (termo[i] for i in ids):
            explica = ""
            if t["explica_en"] or t["explica_es"]:
                explica = (f'<span class="termo-explica"><span lang="en">{E(t["explica_en"])}</span>'
                           f'<span lang="es">{E(t["explica_es"])}</span></span>')
            usa_cat = t.get("categoria") and t.get("foto_da_categoria", True) and tem_foto_real(CAT[t["categoria"]])
            foto = foto_cat(CAT[t["categoria"]]) if usa_cat else IMG_PADRAO
            img = f'<span class="termo-img"><img src="{E(foto)}" alt="" width="96" height="72" loading="lazy"></span>'
            lis.append(f"""
      <li><div class="termo">
        {img}<span class="termo-texto"><span class="termo-pt">{E(t['pt'])}</span>
        <span class="termo-trad"><span lang="en">{E(t['en'])}</span><span aria-hidden="true"> · </span><span lang="es">{E(t['es'])}</span></span>{explica}</span>
      </div></li>""")
        secoes.append(f'<section class="guia-secao" id="{s["id"]}"><h2 class="sub-serif"><span lang="en">{E(s["en"])}</span> · '
                      f'<span lang="es">{E(s["es"])}</span></h2><ul class="termos">{"".join(lis)}\n    </ul></section>')
    # pontos da carne também no guia
    lis = "".join(f"""
      <li><div class="termo">
        <span class="termo-img termo-img-ponto">{svg_ponto(p['cor'], 72)}</span><span class="termo-texto"><span class="termo-pt">{E(p['pt'])}</span>
        <span class="termo-trad"><span lang="en">{E(p['en'])}</span></span>
        <span class="termo-explica"><span lang="en">{E(p['explica_en'])}</span></span></span>
      </div></li>""" for p in PONTOS["pontos"])
    secoes.append(f'<section class="guia-secao" id="carne"><h2 class="sub-serif"><span lang="en">Steak</span> · '
                  f'<span lang="es">Carne</span></h2><ul class="termos">{lis}\n    </ul></section>')

    corpo = f"""
<h1 class="titulo-secao titulo-sem-linhas">{''.join(f'<span lang="{l}">{E(t)}</span>' for l, t in zip(("en", "es"), GUIA['titulo'].split(" · ")))}</h1>
<p class="guia-instrucao"><span lang="en">{E(GUIA['instrucao_en'])}</span><br><span lang="es">{E(GUIA['instrucao_es'])}</span></p>
{''.join(secoes)}
"""
    return pagina(titulo="Guide · Guía · Espetô", corpo=corpo, chave="guia", caminho="/guia/", letreiro=False)


# ---------------------------------------------------------------- índice de busca
def indice_busca():
    itens = []
    def chave(i):
        c = CAT[i["categoria"]]
        sub = next((s["ordem"] for s in c["subcategorias"] if s["id"] == i["subcategoria"]), 0)
        return (c["ordem"], sub, i["ordem"])

    for it in sorted(ITENS, key=chave):
        c = CAT[it["categoria"]]
        sub = next((s["nome"] for s in c["subcategorias"] if s["id"] == it["subcategoria"]), "") or ""
        texto = " ".join([it["nome"], it["descricao"] or "", c["nome"], sub, it.get("unidade") or ""]
                         + [o["nome"] for o in it["opcoes"]] + [v["rotulo"] for v in it["variantes"]])
        itens.append({
            "n": it["nome"], "c": c["nome"], "u": url_item(it), "p": preco_texto(it), "h": norm(texto),
            "sem_carne": it["sem_carne"], "sem_gluten": it["sem_gluten"], "sem_alcool": it["sem_alcool"],
            "vo": [o["nome"] for o in it["opcoes"] if o["sem_carne"]],
        })
        if not disponivel(it):
            itens[-1]["x"] = 1
    # só itens do cardápio: os termos em inglês e espanhol do guia ficam fora da busca
    return {"itens": itens}


# ---------------------------------------------------------------- build
def robots_txt():
    """Com a indexação ligada, libera tudo e aponta o sitemap; desligada, pede para não rastrear."""
    if not CASA.get("indexar_no_google"):
        return "User-agent: *\nDisallow: /\n"
    return f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"


def sitemap_xml(caminhos):
    urls = "".join(f"  <url><loc>{E(SITE + c)}</loc></url>\n" for c in caminhos)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")


def escrever(rel, conteudo):
    destino = DIST / rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(conteudo, encoding="utf-8")


def main():
    global V_CSS, V_JS
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SRC, DIST)
    V_CSS = hash_arquivo(SRC / "css" / "site.css")
    V_JS = hash_arquivo(SRC / "js" / "site.js")
    escrever("index.html", pagina_inicio())
    escrever("cardapio/index.html", pagina_cardapio())
    for c in CATS:
        escrever(f"cardapio/{c['id']}/index.html", pagina_categoria(c))
    escrever("guia/index.html", pagina_guia())
    caminhos = ["/", "/cardapio/"] + [f"/cardapio/{c['id']}/" for c in CATS] + ["/guia/"]
    escrever("robots.txt", robots_txt())
    if CASA.get("indexar_no_google"):
        escrever("sitemap.xml", sitemap_xml(caminhos))
    escrever("busca.json", json.dumps(indice_busca(), ensure_ascii=False, separators=(",", ":")))
    paginas = len(list(DIST.rglob("index.html")))
    print(f"dist/ gerado: {paginas} páginas, {len(ITENS)} itens, {len(CATS)} categorias")


V_CSS = V_JS = ""
if __name__ == "__main__":
    main()
