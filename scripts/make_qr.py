"""Gera os QR codes das mesas: um SVG por mesa (para a gráfica) e um PNG de prévia.

Cada QR abre https://<domínio>/cardapio/?mesa=N. A v1 ignora o `mesa`, mas ele fica
gravado no QR impresso para uso futuro. Embaixo do QR vai o endereço curto,
para quem tem celular que não lê QR.

Uso (precisa do pacote `segno`, fora do build do site):
    pip install segno
    python3 scripts/make_qr.py --mesas 20
    python3 scripts/make_qr.py --mesas 20 --dominio vemproespeto.com.br --saida qr

Não imprima em quantidade antes de o domínio abrir o site com https.
"""
import argparse
import pathlib

import segno

TINTA = "#2B1A14"   # módulos escuros: contraste máximo para a câmera ler no escuro do bar
FUNDO = "#FFFFFF"
MARROM = "#8A220B"


def svg_mesa(url, endereco, mesa, mm=60):
    """Cartão quadrado: QR em cima, endereço e número da mesa embaixo. Medidas em mm."""
    qr = segno.make(url, error="q")
    n = qr.symbol_size(border=0)[0]
    lado = mm - 8                       # QR com 4 mm de margem de cada lado
    mod = lado / n
    caminhos = []
    for y, linha in enumerate(qr.matrix):
        for x, escuro in enumerate(linha):
            if escuro:
                caminhos.append(f"M{4 + x * mod:.3f} {4 + y * mod:.3f}h{mod:.3f}v{mod:.3f}h{-mod:.3f}z")
    altura = mm + 16
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{mm}mm" height="{altura}mm" viewBox="0 0 {mm} {altura}">
  <rect width="{mm}" height="{altura}" fill="{FUNDO}"/>
  <path d="{''.join(caminhos)}" fill="{TINTA}" shape-rendering="crispEdges"/>
  <text x="{mm / 2}" y="{mm + 4.5}" text-anchor="middle" font-family="Poppins, Arial, sans-serif" font-size="4.6" font-weight="700" fill="{MARROM}">{endereco}</text>
  <text x="{mm / 2}" y="{mm + 11}" text-anchor="middle" font-family="Poppins, Arial, sans-serif" font-size="3.6" fill="{TINTA}">Mesa {mesa}</text>
</svg>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mesas", type=int, required=True, help="quantas mesas (1 a N)")
    ap.add_argument("--dominio", default="vemproespeto.com.br")
    ap.add_argument("--saida", default="qr", help="pasta de saída (fica fora do git)")
    a = ap.parse_args()

    saida = pathlib.Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    for m in range(1, a.mesas + 1):
        url = f"https://{a.dominio}/cardapio/?mesa={m}"
        (saida / f"mesa-{m:02d}.svg").write_text(svg_mesa(url, a.dominio, m), encoding="utf-8")
        segno.make(url, error="q").save(saida / f"mesa-{m:02d}.png", scale=12, border=4, dark=TINTA)
    print(f"{a.mesas} QRs em {saida}/ (SVG para imprimir, PNG para conferir)")


if __name__ == "__main__":
    main()
