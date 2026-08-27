# Buscar itens de ARP disponíveis para adesão

Consulta, pela API pública do Compras.gov.br, itens de Ata de Registro de Preços
com **saldo ainda disponível para adesão (carona)** — as mesmas informações que a
tela `Solicitar adesão` do Contratos.gov.br mostra, só que buscáveis em escala
nacional e sem precisar saber a ata de antemão.

Sem login, sem token, sem navegador. Fonte:
`https://dadosabertos.compras.gov.br` (módulo `modulo-arp`).

**Site:** https://decampos603.github.io/adesao-arp/

Há duas formas de usar: a **CLI** (consulta pontual, gera planilha) e o
**site de busca** publicado no GitHub Pages. O plano de fundo e a análise das
APIs estão em [PLANO.md](PLANO.md).

## Instalação

```bash
pip install -r requirements.txt
```

## Uso

O caminho mais rápido é por código CATMAT:

```bash
python buscar_adesao.py --catmat 429464 --out saida/oxigenio.xlsx
```

Saída real (26/08/2026):

```
CATMAT    Descricao                                       UASG ger  Ata          Item    Fornecedor                  Valor unitar  Saldo adesao   Qtd sugerida  Dias r
429464    GÁS COMPRIMIDO, NOME OXIGÊNIO, ASPECTO FÍSICO…  160199    00274/2026   00001   AIR LIQUIDE BRASIL LTDA             2,59        200.000        50.000     253
429464    GÁS COMPRIMIDO, NOME OXIGÊNIO, ASPECTO FÍSICO…  154054    00036/2025   00034   WHITE MARTINS GASES INDUS…         18,50          1.220           305      51
```

Cada linha é digitável direto na tela de adesão: UASG gerenciadora, ata/ano,
compra/ano, modalidade, fornecedor, número do item e quantidade.

### Outros filtros

```bash
# Todas as variantes de um item (PDM agrupa as descrições irmãs)
python buscar_adesao.py --pdm 14936 --dias-min 90

# Tudo o que uma UASG gerenciadora tem registrado
python buscar_adesao.py --uasg 160345

# Refinando a descrição por palavras (todas precisam aparecer, sem acento)
python buscar_adesao.py --pdm 14936 --texto oxigenio medicinal

# Já calculando quanto pedir, dada a sua necessidade
python buscar_adesao.py --catmat 429464 --necessidade 8000
```

### Achar o CATMAT a partir de texto

A API **não** faz busca textual (veja *Limitações*). Para isso existe um índice
local, construído uma vez a partir do catálogo:

```bash
python buscar_adesao.py catalogo --construir --classe 7110 --classe 7125
python buscar_adesao.py catalogo --buscar "armario epoxi"
```

`--construir` sem `--classe` baixa o CATMAT inteiro (343.880 itens, ~688 páginas,
alguns minutos). Com `--classe` leva segundos.

## Como o "disponível" é calculado

O passo lento consulta `3_consultarUnidadesItem`, que devolve exatamente os campos
que a tela usa:

| Campo da API | Significado |
|---|---|
| `aceitaAdesao` | se o item está habilitado para carona |
| `qtdLimiteAdesao` | teto total de adesões do item (= 2× o registrado) |
| `saldoAdesoes` | **quanto desse teto ainda sobra** |

A quantidade sugerida é `min(saldoAdesoes, 50% da quantidade registrada, sua
necessidade)` — os limites do Decreto 11.462/2023, arts. 31-32. **Confira o texto
vigente do decreto antes de usar isso como corte formal:** a aritmética foi
verificada contra os dados, a citação legal não.

### Quase metade das atas não admite carona

Na base publicada de **116.436 itens vigentes**, apenas **73.237 (62,9%)** estão
abertos a adesão. Os outros **43.199 (37,1%)** vêm com `maximoAdesao` zero: a ata
não admite carona.

Numa amostra dos 12 maiores grupos (21.017 itens), a distribuição fina foi:
46,9% com zero, 52,6% com exatamente o dobro do registrado e 0,4% com outra
razão — todos casos de quantidade registrada = 1. A proporção varia por grupo;
o número global é o do parágrafo acima, e o site o recalcula a cada publicação.

Nenhum item com limite zero apresentou saldo positivo, o que confirma a leitura.
Por isso o site **oculta esses itens por padrão** (há um botão para mostrá-los) e
os marca como *não permite* em vez de "0" — e não exibe para eles o "máximo por
órgão", que sugeriria uma quantidade que o sistema recusaria.

Na tabela, `?` em *Saldo adesão* significa **não consultado**, não zero — o
enriquecimento roda só nos `--limite` itens mais baratos (padrão 40). Aumente
com `--limite`: o endpoint costuma responder em 0,2 s, mas trava por dezenas de
segundos de vez em quando.

## Site de busca (GitHub Pages)

Além da CLI, há um site estático para pesquisar os itens de forma rápida:
digite o que precisa ("armário aço", "oxigênio", "roupeiro", "epóxi"), escolha o
grupo, e a tabela
mostra preço, órgão gerenciador, ata, fornecedor, limite de adesão e vigência.
O botão **Usar** abre os dados já no formato dos campos da tela
`Solicitar adesão`, com um "Copiar tudo".

### Por que os dados são pré-gerados

A API **não envia `Access-Control-Allow-Origin`**. A resposta chega com HTTP 200
e `Vary: Origin`, mas sem o cabeçalho ACAO — então o navegador bloqueia a
leitura, e um site estático não consegue consumi-la. Por isso um job varre a API
por fora (Python, sem CORS) e publica JSON.

Como são ~850 mil itens vigentes (137.830 atas × 6,2 itens em média), os dados
são **fatiados por PDM** — o agrupador do catálogo, como "GÁS COMPRIMIDO" ou
"ARMÁRIO AÇO". O site carrega o índice de grupos (pequeno) e só busca a fatia do
grupo que você escolher.

O índice guarda, além do nome do grupo, as **palavras mais frequentes das
descrições** dele. Sem isso, procurar "oxigênio" não achava nada — o grupo se
chama "GÁS COMPRIMIDO" e a palavra que a pessoa digita mora na descrição do
item. Foi o primeiro tropeço ao testar a interface.

### Gerar e rodar local

```bash
python gerar_site.py --pdm 14936 --pdm 309 --saldo 400
```

```bash
python -m http.server 8155 --directory site
```

Para a varredura nacional completa, `python gerar_site.py --meses 24 --saldo 5000`.

### Publicar

O workflow [`.github/workflows/publicar-site.yml`](.github/workflows/publicar-site.yml)
roda todo dia às 06h40 (BRT) e publica via **Pages → Source: GitHub Actions** —
os dados vão como artefato, sem serem commitados, então o repositório não incha.
Em Settings → Pages, escolha **GitHub Actions** como origem.

### Custo medido

| Etapa | Medição |
|---|---|
| Varredura nacional, 24 meses | ~2.540 páginas × 1,3 s ≈ **55 min** |
| Verificação de saldo, 6 threads | **0,57 s/item** (393 de 400 no teste) |
| 5.000 itens com saldo verificado | ≈ **47 min** |

Sequencial, a verificação de saldo custa 3,5 a 8,7 s por item — as travadas do
endpoint são espera, não CPU, então algumas threads resolvem. Cerca de 1,8% das
chamadas falham e o item fica marcado como **não verificado** (nunca como zero).

Os itens sem saldo verificado mostram o **limite legal** de adesão (o dobro do
registrado), não o saldo remanescente. O site avisa isso no topo.

## Limitações medidas

Todas verificadas contra o serviço em 26/08/2026, não supostas:

1. **`tamanhoPagina` só aceita 10 a 500.** Fora disso, HTTP 400.
2. **`3_consultarUnidadesItem` tem latência irregular.** Medido em 15 chamadas
   sem cache: mediana 0,2 s, média 2,1 s, máximo 10,7 s. O comum é ser rápido,
   mas travadas de dezenas de segundos acontecem — daí o cache em disco
   (`cache/`, 12 h) e o `--limite`. `4_consultarEmpenhosSaldoItem` já levou
   mais de 200 s numa chamada.
3. **`numeroItem` exige 5 dígitos.** `00002` funciona; `2` devolve lista vazia
   *sem erro*. O código faz o `zfill` sozinho.
4. **A API não filtra por vigência final.** O intervalo obrigatório é de vigência
   *inicial*; o corte de "ainda vigente" é feito localmente (`--dias-min`).
5. **Não há busca textual na API.** `descricaoItem` do catálogo só casa descrição
   exata — testado com `ARMARIO`, `ARMÁRIO`, `armario` e `OXIGÊNIO`, todos com
   `totalRegistros: 0`. Por isso o índice local.
6. **Escopo: o que está no SIASG.** A maioria é federal, mas há entes estaduais e
   municipais cadastrados — o teste trouxe, por exemplo, a UASG 925550
   (Secretaria de Estado da Saúde Pública). Não é, portanto, uma base
   exclusivamente federal, nem cobre todos os entes: quem publica só no PNCP
   fica de fora, e lá não existe `maximoAdesao`, então a conta de
   disponibilidade não fecha por aquele caminho.
7. **Contratos.gov.br não tem API pública** (`/api/swagger.json`, `/api/v1/arp`,
   `/api/arp` → 404). Solicitar a adesão continua sendo manual, na tela.

Uma varredura sem nenhum filtro exige `--tudo`: só a janela de um mês tem ~53 mil
itens.

## Estrutura

```
adesao/api.py         cliente HTTP: paginação, backoff, cache em disco
adesao/busca.py       coleta, cortes locais, saldo de adesão, quantidade sugerida
adesao/catalogo.py    índice CATMAT local em SQLite FTS5
adesao/relatorio.py   tabela no console e planilha .xlsx
buscar_adesao.py      CLI de consulta
gerar_site.py         gera site/data/ (índice + uma fatia por PDM)
site/index.html       interface de busca, autocontida
.github/workflows/    publicação diária no GitHub Pages
```
