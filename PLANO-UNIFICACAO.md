# Plano de unificação — Oportunidades, Adesão e Raio-X num só site

Juntar três produtos num **único site no GitHub Pages**:

| Seção | Origem | Pergunta que responde | Como funciona |
|---|---|---|---|
| **Oportunidades** | `Monitor-Contratacoes-Diario` | O que está sendo licitado agora? | **Busca ao vivo** no PNCP |
| **Adesão** | `Agente-Adesao-ARP` (no ar) | Dá para pegar carona em ata de outro órgão? | Dados gerados por Action |
| **Raio-X** | `Agente-Raio-X-Fornecedor` | Com quem eu estaria lidando? | **Consulta ao vivo** em API hospedada |

Decisões tomadas: o "procurador" é o Monitor; o Raio-X vai para API hospedada,
**sem histórico**; o Monitor **não tem escopo fixo** — filtros digitados na hora.

---

## 1. As duas decisões cortaram a maior parte do trabalho

Antes de replanejar, testei o que elas tornam possível. As duas simplificam
radicalmente o desenho anterior.

### "Filtros na hora" elimina a coleta diária inteira

O plano anterior previa um acumulador versionado, porque o Monitor coleta **um
dia por execução** e um site de oportunidades precisa da janela do que ainda
está aberto. Isso morreu, e por um motivo verificado:

```
GET https://pncp.gov.br/api/search/?q=...&tipos_documento=edital&pagina=1
    access-control-allow-origin: *
```

**As duas APIs do PNCP mandam `Access-Control-Allow-Origin: *`** — tanto a de
consulta por publicação quanto a de **busca textual** que o próprio portal usa.
O navegador pode chamá-las direto. Ao contrário da API do Compras.gov.br, que
não manda o cabeçalho e por isso obrigou os dados pré-gerados da Adesão.

A busca textual entrega exatamente o que a seção precisa:

| Parâmetro | Testado | Efeito medido |
|---|---|---|
| `q` | ✅ | `q=oxigenio` → 25.566 resultados |
| `ufs` | ✅ | `+ufs=RJ` → 839 |
| `status` | ✅ | `+status=recebendo_proposta` → 500 |
| `tipos_documento` | ✅ | **obrigatório** — sem ele a resposta vem vazia |
| `pagina`, `tam_pagina` | ✅ | paginação |
| `modalidades` | ⚠️ | a conexão caiu no teste; o portal usa, mas **não confirmei** |

E cada resultado já traz `uf`, `esfera_nome`, `poder_nome`, `municipio_nome`,
`orgao_nome`, `unidade_nome`, `modalidade_licitacao_nome`, `situacao_nome`,
`valor_global`, as datas de vigência e **`permite_adesao`**.

→ **A seção Oportunidades vira uma página estática pura.** Zero backend, zero
Action, zero dado armazenado. O navegador do usuário faz a busca.

Consequência: o `config.json` do Monitor (hoje saúde/RJ) **não governa o site**.
Ele continua governando só o e-mail diário, que vale manter — o e-mail avisa,
o site consulta. São funções diferentes.

### "Sem histórico" destrava o Raio-X em serverless

O que travava era a escrita em disco: SQLite em `dados/historico.db` mais as
pastas `cache/` e `dossies/`. Sem histórico, o SQLite sai de cena junto com os
endpoints `/api/historico` e `/api/historico/{id}` — sobra **um endpoint**:

```
GET /api/raiox/{cnpj}
```

`cache/` e `dossies/` continuam sendo criados por `Config.preparar_diretorios()`,
mas viram descartáveis: apontá-los para `/tmp` basta, porque cache é otimização
e o dossiê pode voltar no corpo da resposta em vez de ir para o disco.

→ **Sem estado, serverless serve.** Isso remove o risco que eu tinha marcado
como o maior do plano anterior: a hibernação do contêiner gratuito. O CORS da
API já está aberto (`allow_origins=["*"]`).

---

## 2. Arquitetura

```
  ┌──────────────────────── GitHub Pages (estático) ────────────────────────┐
  │                                                                         │
  │   Oportunidades          Adesão                 Raio-X                  │
  │   busca ao vivo          data/pdm/*.json        consulta ao vivo        │
  │        │                      ▲                      │                  │
  └────────┼──────────────────────┼──────────────────────┼──────────────────┘
           │ CORS *               │                      │ CORS *
           ▼                      │                      ▼
   ┌───────────────┐    ┌─────────┴──────────┐   ┌──────────────────┐
   │ PNCP          │    │ GitHub Actions     │   │ API Raio-X       │
   │ /api/search/  │    │ varredura ARP      │   │ 1 endpoint       │
   │ (público)     │    │ (Compras.gov.br    │   │ chaves em env    │
   └───────────────┘    │  não tem CORS)     │   └──────────────────┘
                        └────────────────────┘
```

**Duas de três seções não guardam nada.** Só a Adesão precisa de dados gerados,
e só porque a API dela não permite chamada do navegador. Essa é a única razão
pela qual ainda existe uma Action.

Isso precisa aparecer na interface: Adesão mostra "atualizado em <data>";
Oportunidades e Raio-X mostram "consultado agora".

---

## 3. O ganho real da unificação

Não é ter três coisas no mesmo endereço — é o **CNPJ como chave de junção**.

Cada item de ata traz `niFornecedor`. Então cada linha da tabela de Adesão ganha
um botão **"Raio-X deste fornecedor"** que chama a API com o CNPJ que já está
ali. Hoje isso é copiar, abrir outro sistema e colar.

**Ressalva que muda o desenho:** em licitação aberta não há vencedor, e o CNPJ
disponível é o do **órgão comprador**. Oferecer "Raio-X do fornecedor" numa
oportunidade seria vender o que não existe. Ali a ponte é outra — e melhor:
o resultado da busca traz **`permite_adesao`**, então de uma ata encontrada nas
Oportunidades dá para pular direto para a seção de Adesão.

Ligações, por retorno:

1. **Adesão → Raio-X** pelo `niFornecedor`. Um clique, alto valor.
2. **Oportunidades → Adesão** pelo `permite_adesao` e pelo número de controle
   PNCP, que existe nos dois lados. É o cruzamento de maior impacto: antes de
   licitar, ver se dá para pegar carona.
3. **Adesão → Oportunidades** pela UASG: quem gerencia a ata está comprando o quê.

---

## 4. Estrutura do repositório

Recomendo **crescer o `adesao-arp`** em vez de criar repo novo: Pages já está
configurado com origem Actions, o workflow roda e o histórico existe. Renomear
muda a URL do Pages (o GitHub redireciona o repositório antigo).

```
central-contratacoes/            (adesao-arp renomeado)
  site/
    index.html                   casca + navegação entre as três seções
    oportunidades.html           busca no PNCP, 100% cliente
    adesao.html                  o index.html atual, renomeado
    raiox.html                   consulta à API hospedada
    assets/comum.css             tokens, tema claro/escuro, tabela
    assets/comum.js              pt-BR, semAcento, pontuação de busca
    data/                        só da Adesão; gerado, não versionado
  adesao/                        o pacote Python atual, intacto
  gerar_site.py                  inalterado
  api-raiox/                     o Raio-X preparado para hospedagem
  .github/workflows/publicar.yml
```

Nada de acumulador, nada de dado versionado: o plano anterior precisava disso e
não precisa mais.

---

## 5. Fases

### Fase 1 — Casca e navegação
Extrair de `site/index.html` o CSS e os utilitários (`moeda`, `num`, `dia`,
`semAcento`, `pontuar`) para `assets/comum.*`; criar a casca com três abas;
renomear a página atual para `adesao.html`.
**Pronto quando:** o site publicado se comporta como hoje, sob a nova navegação.

### Fase 2 — Oportunidades (agora a mais barata, então primeiro)
Página que monta a query, chama `/api/search/` e desenha a tabela. Campo de
texto livre mais filtros de UF, status, tipo de documento e modalidade.
**Pronto quando:** uma busca por texto devolve o mesmo total que a mesma busca
no portal do PNCP.

**Dois cuidados que os testes impuseram:**
- `tipos_documento` é obrigatório. Sem ele a resposta vem **vazia, com HTTP 200** —
  não é erro, é silêncio. A página precisa mandá-lo sempre.
- A API **derruba conexões em rajada**. Numa sequência rápida de requisições, as
  seguintes voltaram vazias ou nem completaram. Busca interativa é naturalmente
  espaçada, mas a página precisa de *debounce* no digitar, uma tentativa de
  repetição e um estado de erro honesto — nunca mostrar "nenhum resultado"
  quando o que houve foi conexão derrubada. É o mesmo princípio do Raio-X:
  *"consultei e nada consta"* não é *"não consegui consultar"*.

### Fase 3 — Raio-X
Remover o histórico (`raiox/db.py`, os dois endpoints, o `startup_event`),
apontar `cache/` e `dossies/` para `/tmp`, publicar com as chaves como variáveis
de ambiente, escrever `raiox.html`.
**Pronto quando:** um CNPJ conhecido devolve o mesmo parecer do CLI local, e a
tela distingue os cinco estados de fonte (`OK_SEM_ACHADO`, `OK_COM_ACHADO`,
`INDISPONIVEL`, `SEM_CREDENCIAL`, `NAO_AUTOMATIZAVEL`) em vez de reduzir tudo a
verde e vermelho. Essa distinção é a tese do Raio-X; uma interface descuidada a
destrói.

Ligar o botão **"Raio-X deste fornecedor"** na tabela de Adesão.

### Fase 4 — Cruzamentos
Oportunidades → Adesão pelo `permite_adesao` e pelo número de controle PNCP.

---

## 6. Riscos, com o que fazer sobre cada um

| Risco | Por que é real | O que fazer |
|---|---|---|
| PNCP derruba rajadas | Medido: requisições seguidas voltaram vazias | *Debounce*, uma repetição, estado de erro explícito |
| `tipos_documento` ausente | Vazio com HTTP 200 — falha silenciosa | Mandar sempre; tratar vazio como suspeito, não como "nada consta" |
| `modalidades` não confirmado | A conexão caiu no teste | Verificar antes de expor o filtro |
| Chave do Raio-X vazar | Uma linha errada em JS público basta | A chave só existe no servidor |
| Partida a frio do serverless | Existe, mas sem hibernação de contêiner | Medir; provavelmente não precisa de aviso |
| Site pesado | A Adesão gera dezenas de MB | Manter o fatiamento por PDM sob demanda |
| Dependência de terceiro em tempo real | Duas seções param se PNCP ou a API caírem | Mensagem clara de indisponibilidade; a Adesão continua servindo offline |

---

## 7. Decisões que ainda são suas

1. **Nome e endereço.** `central-contratacoes` é sugestão; a URL do Pages muda
   com o nome do repositório e o link atual da Adesão deixa de valer.
2. **O e-mail diário do Monitor.** Mantê-lo com o escopo saúde/RJ, mudar o
   escopo, ou aposentá-lo agora que a busca é livre no site?
