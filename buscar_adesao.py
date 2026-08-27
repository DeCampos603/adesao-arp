# -*- coding: utf-8 -*-
"""Consulta itens de Ata de Registro de Precos disponiveis para adesao.

Exemplos:

  # Por codigo CATMAT (caminho mais rapido e preciso)
  python buscar_adesao.py --catmat 429464

  # Por PDM (agrupa todas as variantes de um item)
  python buscar_adesao.py --pdm 14936 --dias-min 90

  # Tudo o que uma UASG gerenciadora tem registrado
  python buscar_adesao.py --uasg 160345

  # Filtrando a descricao por palavras (todas precisam aparecer)
  python buscar_adesao.py --pdm 14936 --texto oxigenio medicinal

  # Indice CATMAT local, para achar o codigo a partir de texto
  python buscar_adesao.py catalogo --construir --classe 7110
  python buscar_adesao.py catalogo --buscar "armario aco"
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from adesao import busca, catalogo, relatorio
from adesao.api import ApiErro, Cliente


def _cliente(args) -> Cliente:
    return Cliente(dir_cache=args.cache, ttl_horas=args.ttl)


def cmd_catalogo(args) -> int:
    cli = _cliente(args)
    if args.construir:
        catalogo.construir(cli, args.indice, classes=args.classe or None,
                           max_paginas=args.max_paginas)
        return 0
    if args.buscar:
        achados = catalogo.buscar(args.buscar, args.indice, limite=args.limite_busca)
        if not achados:
            print("Nada encontrado no indice.")
            return 1
        for a in achados:
            print(f"{a['codigo_item']:>8}  PDM {a['codigo_pdm'] or '-':>6}  "
                  f"{(a['descricao'] or '')[:100]}")
        print(f"\n{len(achados)} itens. Use o codigo com: "
              f"python buscar_adesao.py --catmat <codigo>")
        return 0
    print("Use --construir ou --buscar TEXTO.")
    return 1


def cmd_buscar(args) -> int:
    if not any([args.catmat, args.pdm, args.uasg, args.fornecedor]):
        print("ERRO: informe ao menos um filtro (--catmat, --pdm, --uasg ou "
              "--fornecedor).\n"
              "Sem filtro a consulta varre o pais inteiro: so a janela de um mes\n"
              "tem ~53 mil itens. Se e isso mesmo que voce quer, use --tudo.",
              file=sys.stderr)
        if not args.tudo:
            return 2

    cli = _cliente(args)
    hoje = date.today()

    candidatos = busca.coletar_candidatos(
        cli, meses=args.meses, catmats=args.catmat, pdms=args.pdm,
        uasgs=args.uasg, fornecedor=args.fornecedor, modalidade=args.modalidade,
        termos=args.texto, dias_min=args.dias_min, hoje=hoje)

    if not candidatos:
        print("\nNenhuma ata vigente bateu com esses filtros.")
        return 1

    if args.sem_saldo:
        for it in candidatos:
            it["_saldoConsultado"] = False
    else:
        busca.enriquecer_com_saldo(cli, candidatos, limite=args.limite)

    linhas = busca.montar_linhas(candidatos, necessidade=args.necessidade,
                                 so_disponiveis=not args.incluir_indisponiveis)
    relatorio.imprimir_console(linhas, top=args.top)

    if linhas and args.out:
        caminho = relatorio.salvar_xlsx(linhas, args.out)
        print(f"\nPlanilha: {caminho}")
    return 0 if linhas else 1


def main(argv=None) -> int:
    # O console do Windows abre em cp1252 e engole os acentos das descricoes.
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass

    p = argparse.ArgumentParser(
        prog="buscar_adesao",
        description="Itens de ARP disponiveis para adesao (Compras.gov.br, API publica).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__)
    p.add_argument("--cache", default="cache", help="pasta de cache (padrao: cache)")
    p.add_argument("--ttl", type=float, default=12.0,
                   help="validade do cache em horas (padrao: 12)")

    sub = p.add_subparsers(dest="comando")
    pc = sub.add_parser("catalogo", help="indice CATMAT local para busca por texto")
    pc.add_argument("--construir", action="store_true")
    pc.add_argument("--buscar", metavar="TEXTO")
    pc.add_argument("--classe", type=int, action="append",
                    help="restringe a construcao a uma classe (repetivel)")
    pc.add_argument("--indice", default=str(catalogo.CAMINHO_PADRAO))
    pc.add_argument("--max-paginas", type=int, default=0)
    pc.add_argument("--limite-busca", type=int, default=20)
    pc.set_defaults(func=cmd_catalogo)

    # Filtros da busca principal (tambem validos sem subcomando).
    g = p.add_argument_group("filtros")
    g.add_argument("--catmat", type=int, action="append", help="codigo CATMAT (repetivel)")
    g.add_argument("--pdm", type=int, action="append", help="codigo PDM (repetivel)")
    g.add_argument("--uasg", action="append", help="UASG gerenciadora (repetivel)")
    g.add_argument("--fornecedor", help="CNPJ do fornecedor")
    g.add_argument("--modalidade", help="codigo da modalidade (05 = Pregao)")
    g.add_argument("--texto", nargs="+", metavar="TERMO",
                   help="filtra a descricao; todos os termos precisam aparecer")
    g.add_argument("--meses", type=int, default=24,
                   help="janela retroativa de inicio de vigencia (padrao: 24)")
    g.add_argument("--dias-min", type=int, default=30,
                   help="vigencia restante minima em dias (padrao: 30)")
    g.add_argument("--necessidade", type=float,
                   help="quantidade que voce precisa; entra no calculo da sugerida")
    g.add_argument("--tudo", action="store_true",
                   help="permite varredura sem filtro (lenta)")

    s = p.add_argument_group("saida")
    s.add_argument("--limite", type=int, default=40,
                   help="quantos itens tem o saldo consultado (endpoint lento; padrao: 40)")
    s.add_argument("--sem-saldo", action="store_true",
                   help="pula a consulta de saldo; mostra so o teto legal de adesao")
    s.add_argument("--incluir-indisponiveis", action="store_true",
                   help="mantem na lista itens com saldo zero ou que nao aceitam adesao")
    s.add_argument("--top", type=int, default=25, help="linhas no console (padrao: 25)")
    s.add_argument("--out", help="caminho do .xlsx de saida")

    args = p.parse_args(argv)
    func = getattr(args, "func", cmd_buscar)
    try:
        return func(args)
    except ApiErro as e:
        print(f"ERRO de API: {e}", file=sys.stderr)
        return 3
    except FileNotFoundError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 4
    except KeyboardInterrupt:
        print("\nInterrompido.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
