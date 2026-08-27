# Agente Adesão ARP — plano

> **Status:** as fases 1 a 3 já estão implementadas e testadas —
> veja [README.md](README.md) para o uso da ferramenta `buscar_adesao.py`.

Descobrir, em escala nacional, **itens de Ata de Registro de Preços com saldo
disponível para adesão (carona)**, e entregar ao operador uma lista pronta para
ser digitada na tela `Solicitar adesão` do Contratos.gov.br.

Unidade solicitante alvo: **160329 - BCMS**.

---

## 1. A descoberta (resposta à pergunta "tem API?")

**Tem.** `https://dadosabertos.compras.gov.br` — API pública do Compras.gov.br,
**sem token**, especificação em `/v3/api-docs`, Swagger em `/swagger-ui/index.html`.
O módulo `modulo-arp` cobre exatamente o domínio da tela de adesão.

Todos os endpoints abaixo foram **testados ao vivo em 26/08/2026** e retornaram 200.

| Endpoint | Serve para | Parâmetros obrigatórios |
|---|---|---|
| `1_consultarARP` | atas por início de vigência | `dataVigenciaInicialMin/Max` |
| `1.2_consultarARP_FimVigencia` | **atas ainda vigentes** (o filtro que interessa) | `dataVigenciaFinalMin/Max` |
| `1.1_consultarARP_Id` | uma ata pelo `numeroControlePncpAta` | id |
| `2_consultarARPItem` | **busca de itens** por CATMAT, PDM, fornecedor, UASG, modalidade | `dataVigenciaInicialMin/Max` |
| `2.1_consultarARPItem_Id` | todos os itens de uma ata | `numeroControlePncpAta` |
| `3_consultarUnidadesItem` | unidades participantes/caronas do item | `numeroAta`, `unidadeGerenciadora`, `numeroItem` |
| `4_consultarEmpenhosSaldoItem` | **saldo de empenho por item e por unidade** | `numeroAta`, `unidadeGerenciadora` |
| `5_consultarAdesoesItem` | adesões já concedidas no item | `numeroAta`, `unidadeGerenciadora`, `numeroItem` |

### Campos que a tela não mostra e a API dá

`2.1_consultarARPItem_Id` devolve, por item:

```
numeroItem, codigoItem (CATMAT), codigoPdm, descricaoItem, tipoItem,
quantidadeHomologadaVencedor, valorUnitario, valorTotal,
maximoAdesao, quantidadeEmpenhada,
niFornecedor, nomeRazaoSocialFornecedor, situacaoSicaf,
dataVigenciaInicial, dataVigenciaFinal, numeroControlePncpAta, linkAtaPNCP
```

`4_consultarEmpenhosSaldoItem` devolve `quantidadeRegistrada`,
`quantidadeEmpenhada`, `saldoEmpenho` por unidade (GERENCIADORA / participante).

### Como calcular "disponível para adesão"

Quando a ata admite carona, `maximoAdesao == 2 × quantidadeHomologada`
(240 → 480; 505 → 1010; 75.000 → 150.000). Bate com a regra do Decreto
11.462/2023 (teto global de adesões = dobro do registrado; cada carona ≤ 50%
do registrado). **Conferir o texto vigente do decreto antes de usar como
critério de corte** — a aritmética foi verificada, a citação legal não.

**Mas isso só vale para pouco mais da metade dos itens.** Em 21.017 itens
medidos: 46,9% vêm com `maximoAdesao` **zero**, ou seja, a ata não admite
adesão; 52,6% trazem exatamente o dobro; 0,4% são casos de quantidade 1.
Nenhum item de limite zero tinha saldo positivo. Qualquer consumidor desses
dados precisa tratar o zero como "vedado", não como "esgotado".

```
disponivel_adesao   = maximoAdesao − Σ(quantidades de 5_consultarAdesoesItem)
teto_por_solicitacao = 0.50 × quantidadeHomologadaVencedor
qtd_sugerida        = min(necessidade_BCMS, disponivel_adesao, teto_por_solicitacao)
```

Filtros de elegibilidade em cima disso:
`dataVigenciaFinal >= hoje + margem`, `ataExcluido == false`,
`itemExcluido == false`, `situacaoSicaf == "1"`, fornecedor sem sanção
(reaproveitar o **Agente-Raio-X-Fornecedor**).

---

## 2. Limitações medidas (não são suposições)

1. **`tamanhoPagina` só aceita 10 a 500.** Fora disso, HTTP 400 com a mensagem
   `Informe um número de paginação no intervalo de 10 a 500`.
2. **Endpoints 3 e 4 têm latência irregular.** `3_consultarUnidadesItem`
   medido em 15 chamadas sem cache: mediana 0,2 s, média 2,1 s, máximo 10,7 s —
   normalmente rápido, com travadas ocasionais. Já `4_consultarEmpenhosSaldoItem`
   estourou timeout de 90 s e só respondeu com 240 s. Ambos são *por ata* e
   pedem cache em disco.
3. **`2_consultarARPItem` não filtra por vigência final** — o range obrigatório
   é de vigência *inicial*. Retornou ata já vencida (fim em 2025-11-06). O corte
   por "ainda vigente" é do lado do cliente.
4. **Não há busca textual de item na API de ARP.** `2_consultarARPItem` só aceita
   `codigoItem`/`codigoPdm`. E o `descricaoItem` do `modulo-material/4_consultarItemMaterial`
   **não faz busca parcial**: `ARMARIO`, `ARMÁRIO`, `armario` e `OXIGÊNIO`
   retornaram todos `totalRegistros: 0`. Só casa código exato.
   → Procurar "ARMÁRIO … EPÓXI PRETO FOSCO" exige **índice CATMAT local**.
   O catálogo *é* enumerável: `4_consultarItemMaterial?codigoClasse=7110` devolveu
   5.285 itens paginados. Dá para baixar por grupo/classe e indexar.
5. **Escopo federal.** A amostra só trouxe unidades SIASG (UFRGS, Exército,
   EBSERH, INTO). Ata municipal/estadual provavelmente só existe no PNCP
   (`https://pncp.gov.br/api/consulta/v1/atas`, testado, 200) — e essa via **não**
   traz `maximoAdesao`. Tratar cobertura não-federal como não verificada.
6. **Contratos.gov.br não expõe API pública.** `/api/swagger.json`, `/api/v1/arp`
   e `/api/arp` → todos 404. A tela é Laravel autenticado; só via sessão do
   navegador.

---

## 3. O que reusar dos repos existentes

| De onde | O que |
|---|---|
| `Monitor-Contratacoes-Diario` | **é o molde**: cliente HTTP com backoff, `config.json` de escopo, filtro temático por vocabulário com `*`, relatório HTML + XLSX, envio SMTP, GitHub Actions. O agente de adesão é o mesmo esqueleto trocando PNCP por `modulo-arp`. |
| `RoboExtratorPregoes_V2/robo/browser.py`, `fase1_atas.py` | sessão Chrome via CDP na porta 9222, troca de UASG por `POST /alteraruasgusuario` com CSRF, `context.request` reaproveitando cookies. Necessário só na Fase 5. |
| `RoboExtratorPregoes_V2/robo/excel.py`, `classificador_nd.py` | formatação de planilha e classificação de ND por CATMAT — a saída já sai com a ND sugerida. |
| `Agente-Raio-X-Fornecedor` | due diligence do `niFornecedor` antes de sugerir a adesão. |

---

## 4. Arquitetura proposta

```
Agente-Adesao-ARP/
  config.json          escopo: CATMATs/PDMs alvo, classes, vigência mínima,
                       modalidades, UASGs preferenciais, necessidade por item
  catalogo/
    catmat_index.parquet    dump CATMAT por grupo/classe + índice textual
    build_catalogo.py       baixa e reconstrói o índice (mensal)
  adesao/
    api_client.py      cliente dadosabertos: paginação 10..500, backoff,
                       cache em disco por (endpoint, params), timeout 300 s
    fase1_alvos.py     texto livre → CATMAT/PDM via índice local
    fase2_atas.py      1.2_ARP_FimVigencia → atas vigentes; 2_ARPItem por CATMAT
    fase3_saldo.py     por ata candidata: 2.1 + 4 + 5 → disponível para adesão
    fase4_validar.py   fornecedor (Raio-X) + SICAF + ND sugerida
    relatorio.py       XLSX + HTML: uma linha por item aderível
  Logs/ saida/
  run.py
```

**Fase 5 (opcional, navegador):** com a lista pronta, abrir
`contratos.sistema.gov.br` na sessão logada e **apenas pré-preencher** a tela
`Solicitar adesão` (Gerenciadora, compra/ano, modalidade, ata/ano, fornecedor,
item, quantidade), parando antes do botão de envio. O envio é ato administrativo
— fica com o operador, sempre.

### Ordem de execução e custo

Fase 2 é a única varredura ampla; é ela que define o tempo. Fases 3 e 4 rodam só
sobre o funil já estreitado, porque o endpoint 4 pode custar minutos por ata.

---

## 5. Entregável

Planilha + e-mail com, por linha:

`CATMAT | descrição | ND sugerida | UASG gerenciadora | ata/ano | compra/ano |
modalidade | fornecedor + CNPJ | situação SICAF | valor unitário |
qtd registrada | máximo adesão | adesões já feitas | disponível | qtd sugerida |
vigência final | dias restantes | link PNCP`

Ordenada por vantajosidade (menor valor unitário, maior saldo, maior vigência
restante). Cada linha é digitável direto na tela do print.

---

## 6. Sequência de implementação

1. `api_client.py` + cache + os 8 endpoints mapeados (base sólida, testável).
2. `build_catalogo.py` → índice CATMAT local (destrava a busca por texto).
3. Fase 2 sobre um recorte pequeno (1 classe CATMAT, 1 mês) → medir volume real.
4. Fases 3 e 5 → a conta de disponibilidade + planilha.
5. Fase 4 → fornecedor / SICAF / ND.
6. Agendamento (GitHub Actions ou Tarefa do Windows) + e-mail.
7. Fase 5 navegador, só se o preenchimento manual virar gargalo.

**Decisões abertas para o operador:** (a) escopo inicial — classes CATMAT inteiras
ou lista fixa de itens de interesse do BCMS? (b) periodicidade; (c) incluir ou não
atas não-federais via PNCP, sabendo que lá não há `maximoAdesao`.
