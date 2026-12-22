# Cardápio digital do Espetô

> **EN:** Digital menu for Espetô, a real barbecue bar in Belo Horizonte, opened from a QR code on each table. Live at **[vemproespeto.com.br](https://vemproespeto.com.br)**. A dependency-free Python static site generator turns JSON data into fast mobile pages (search, dietary filters, weekly promotions that switch on by time of day, EN/ES guide for tourists), deployed on Render.

Cardápio web do bar Espetô, em Belo Horizonte, aberto pelo QR code da mesa. **No ar em [vemproespeto.com.br](https://vemproespeto.com.br).**

Projeto real, feito para o dono do bar a partir do cardápio em PDF: levantei os requisitos com ele e desenvolvi o site.

## O que o cliente vê

- Cardápio com 19 categorias, busca e filtros (sem carne, sem glúten, sem álcool)
- Início com letreiro, promoções da semana que entram e saem sozinhas pelo dia e horário de São Paulo, Wi-Fi e endereço
- Escolha do ponto da carne e sugestões de "Combina com"
- Guia em inglês e espanhol para turistas
- Aniversários pelo WhatsApp do bar
- Categorias em duas versões, com foto ou em lista, para o dono escolher

## Como é feito

- **Site estático sem dependências:** `build.py` (só Python 3) lê os dados em `data/*.json` e o visual em `src/` e gera as páginas e o índice de busca em `dist/`. Mudar um preço é editar o JSON e rodar o build.
- **Deploy contínuo no Render:** cada `git push` na `main` publica em 1 ou 2 minutos (`render.yaml`).
- **Métricas com Umami**, com eventos nos botões.
- **QR codes** vetoriais por mesa gerados por script, prontos para a gráfica.

**Stack:** Python · HTML, CSS e JavaScript puros · JSON · Render · Umami

## Estrutura

| Pasta ou arquivo | O que tem |
|---|---|
| `data/menu.json` | Categorias e itens: preços em centavos, variantes, sabores, filtros (`sem_carne`, `sem_gluten`, `sem_alcool`), `escolhe_ponto` e "Combina com" |
| `data/promos.json` | As promoções da semana, com regras e selo do item |
| `data/casa.json` | Endereço, horários, Wi-Fi, links, WhatsApp, mensagens do letreiro, fotos do Início e `exibicao_itens` (versão Fotos ou Lista das categorias) |
| `data/pontos.json` | Os 5 pontos da carne |
| `data/guia.json` | Glossário EN/ES e frases úteis |
| `src/` | CSS, JS e imagens. Item sem foto usa a imagem da categoria |
| `build.py` | Gera `dist/`: Início, Cardápio, 19 páginas de categoria, Guia e o índice de busca (`busca.json`) |

## Gerar e ver no navegador

```bash
python3 build.py
cd dist && python3 -m http.server 8000
```

Abra `http://localhost:8000`. Para ver como no celular, no Chrome: F12 e depois o ícone de celular (Ctrl+Shift+M), com um aparelho de ~390 px de largura.

### Parâmetros para validar

| Parâmetro | O que faz |
|---|---|
| `?agora=2026-12-09T19:00` | Simula data e hora de São Paulo. Vale para a aba inteira até `?agora=real`. Um selo azul no canto mostra a simulação |
| `?lembrete=1` | Mostra o lembrete de avaliação na hora. `?lembrete=volta` mostra o texto de quem voltou |
| `?modo=fotos` ou `?modo=lista` | Abre as categorias na versão escolhida (o botão "Fotos \| Lista" faz o mesmo) |

Momentos bons para conferir as promoções: `2026-12-09T15:00` (quarta antes de abrir), `2026-12-09T19:00` (chopp valendo), `2026-12-09T22:00` (chopp acabou e vai para o fim), `2026-12-10T23:30` (aperol, 30 min para acabar) e `2026-12-12T20:00` (sábado, sem promoção).

### Fotos ou Lista

As categorias têm duas versões: cards com foto ou a lista no estilo do PDF. A escolha fica em `data/casa.json`:

```json
"exibicao_itens": { "padrao": "lista", "alternador": false }
```

`padrao` é a versão que abre; `alternador: false` tira o botão "Fotos | Lista".

## Publicar no Render

O `render.yaml` já traz a configuração: no [Render](https://dashboard.render.com), **New > Blueprint**, conectar o GitHub e escolher o repositório. Sem Blueprint, dá para criar um **Static Site** com build command `python3 build.py` e publish directory `dist`.

Cada `git push` na `main` publica sozinho. `dist/` não vai para o git.

## QR codes das mesas

```bash
pip install segno            # só para os QRs; o site continua sem dependências
python3 scripts/make_qr.py --mesas 20
```

Gera em `qr/` um SVG por mesa (vetorial, para a gráfica) e um PNG para conferir, com o endereço e o número da mesa embaixo. Outro domínio: `--dominio`.
