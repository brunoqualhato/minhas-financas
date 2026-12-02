# Finanças pessoais pelo Telegram

O seletor no topo da barra lateral alterna **Minha carteira** e **Minhas finanças**.
O livro caixa em reais tem entradas, saídas, categorias livres, descrição e data;
o painel mostra totais mensais, despesas por categoria, filtros, paginação e edição/exclusão.
Não movimenta dinheiro e não soma o caixa às posições da carteira.

## Telegram

Conecte o chat privado em Configurações e inicie o bot com o perfil `telegram`.
Todos os comandos abaixo usam o mesmo vínculo do proprietário. Grupos e chats
não vinculados não podem consultar finanças ou processar arquivos.

```text
/entrada 5000 | Salário | Pagamento | 2026-12-01
/saida 42,90 | Alimentação | Almoço
/financas
/financas 2026-12
/extrato 2026-12
/categorias
/editar 12 | saida | 45,90 | Alimentação | Almoço | 2026-12-01
/excluir 12
/pendentes
/confirmar 3
/cancelar 3
```

Use vírgula para centavos e ponto apenas para milhares. Valores são positivos;
o tipo define entrada ou saída. Data omitida em novos registros significa hoje
no fuso do proprietário. Use o ID retornado por `/extrato` ao editar/excluir.

Novos lançamentos, edições e exclusões pelo bot geram sugestões persistidas,
válidas por 30 minutos. A confirmação é atômica: repetir a confirmação ou receber
a mesma mensagem novamente não duplica o lançamento. Alterações do painel
invalidam sugestões de edição/exclusão que usavam dados antigos.
`/pendentes` recupera as últimas cinco sugestões válidas após reinício.
O painel atualiza os registros do mês a cada 30 segundos, ou pelo botão Atualizar.

## IA local: texto, documentos, fotos e áudio

Configure LM Studio ou Ollama em **Configurações → IA**, como nos resumos de
investimentos. O mesmo gateway valida a origem autorizada, o JSON estruturado,
os valores, datas e trechos literais de evidência. Não existe fallback em nuvem.
O bot compartilha o limite de concorrência de IA; se ocupado, pede nova tentativa.

Envie, por exemplo, “gastei 42,90 no almoço” ou um comprovante. A IA prepara até
dez lançamentos por mensagem. Confira tipo, valor, data, descrição e categoria;
nada entra no livro caixa antes de tocar em **Confirmar** ou enviar `/confirmar ID`. O modelo pode errar mesmo
com evidência literal. Se o JSON ou a evidência forem inválidos, há uma única
nova tentativa com instruções de correção; persistindo a falha, nada é salvo.
Cada tentativa tem teto de 300 segundos e respeita um timeout global menor configurado. Perguntas sobre o mês atual usam os totais registrados e
são respondidas sem criar lançamentos; para outro mês use `/financas AAAA-MM`.

Formatos e limites:

- Texto livre; PDF (até 80 páginas); TXT/CSV UTF-8.
- Fotos: OCR local com Tesseract e idiomas `por` e `eng` instalados.
- Mensagens de voz/áudio: FFmpeg converte para WAV e whisper.cpp transcreve em português.
- Até 10 MB por arquivo, 5 minutos por áudio e 35 mil caracteres por análise.
- Páginas de PDF sem texto usam OCR local automaticamente: até 10 páginas digitalizadas e 180 segundos de OCR por PDF. Não há salvamento parcial ao exceder o limite.

O LLM recebe texto extraído/transcrito, não o áudio nem os pixels originais.
Arquivos temporários são apagados após extração; o banco guarda os lançamentos
e rascunhos, sem armazenar os arquivos ou a transcrição completa. Rascunhos
expirados continuam no banco para manter a deduplicação. Telegram continua sendo
o transporte dos arquivos, conforme sua política; processamento de IA é feito
no gateway que você configurou. Demonstração não chama gateways ou ferramentas reais.

### Execução local no host

Instale FFmpeg, Tesseract (com `por`/`eng`) e o binário `whisper-cli` do
[whisper.cpp](https://github.com/ggml-org/whisper.cpp). Baixe um modelo multilíngue
compatível seguindo o README oficial. Defina no ambiente do bot:

```dotenv
WHISPER_CLI=/caminho/absoluto/whisper-cli
WHISPER_MODEL=/caminho/absoluto/ggml-base.bin
```

O modelo é um arquivo externo, nunca versionado. Reinicie o bot após mudar essas
variáveis. Texto e PDF com texto funcionam sem ferramentas de áudio/OCR.
A sintaxe do OCR está na [documentação do Tesseract](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html).

### Docker com áudio e OCR (opcional)

A imagem padrão continua leve, sem as ferramentas de áudio/OCR. A extensão
`Dockerfile.media` compila whisper.cpp v1.9.6 para CPU e instala FFmpeg/Tesseract.
Baixe previamente `ggml-base.bin` multilíngue para uma pasta externa e configure
`WHISPER_MODELS_DIR` no `.env` com o caminho absoluto dessa pasta. O arquivo
precisa permitir leitura pelo usuário UID 10001 do container.

```bash
docker compose build api
docker compose -f compose.yaml -f compose.media.yaml --profile telegram build bot
docker compose up -d --no-build --wait api worker beat
docker compose -f compose.yaml -f compose.media.yaml --profile telegram up -d --no-build bot
```

A API aplica a migration `b7c8d9e0f1a2`. Preserve os volumes existentes.
Use os mesmos dois arquivos Compose ao recriar o bot com mídia.
Não baixa modelos automaticamente e não exige serviço pago.
A transcrição CPU pode ser lenta; cada ferramenta tem timeout e a análise fica
fora do loop assíncrono do bot. Falhas não gravam lançamentos automaticamente.

## API e persistência

`GET /api/finance?month=AAAA-MM`, `POST /api/finance/entries` e
`PUT`/`DELETE /api/finance/entries/{id}` exigem sessão. Mutações mantêm a checagem
de Origin. Valores usam Decimal/Numeric no backend. Tabelas `finance_entries`
e `finance_drafts` são incluídas no backup PostgreSQL normal. Há auditoria das
mutações, sem registrar documentos/transcrições nos detalhes de auditoria.

Não há conciliação bancária, cartões/parcelas, recorrência nem Open Finance nesta versão.

## Verificações reais, por opção explícita

O script `scripts/check_finance_live.py` usa somente lançamentos fictícios e um
SQLite em memória. Lê a configuração ativa do gateway, mas não grava lançamentos
no banco do proprietário. Os testes normais (`pytest`) continuam sem rede.

```bash
# LLM real, sem envio Telegram:
docker compose run --rm --no-deps -T api python - < scripts/check_finance_live.py
# LLM + OCR/PDF reais + envio/download no Telegram do proprietário vinculado:
docker compose -f compose.yaml -f compose.media.yaml --profile telegram run --rm --no-deps -T bot python - --media --telegram < scripts/check_finance_live.py
```

Para testar também Whisper, gere um áudio sintético OGG dizendo “hoje gastei
quarenta e dois reais e noventa centavos no almoço”, monte o arquivo no container
como somente leitura e passe `--audio /caminho/no/container/audio.ogg`. O resultado
é JSON com etapas, duração e sucesso; tokens e IDs de chat não são exibidos.
`--telegram` envia mensagem e arquivos de teste reais. A ida e volta de arquivos
valida a API Telegram; o recebimento de uma mensagem escrita pela pessoa exige
uma interação pelo aplicativo Telegram.

### Validação em 1 de dezembro de 2026

- `npm ci && npm run check`: 67 testes, formatação, lint e build aprovados.
- `uv run pytest -q`: 215 testes aprovados, incluindo OCR de PDF digitalizado e correção limitada de evidência.
- Telegram: autenticação do bot e envio/download reais de PDF, foto e voz no chat vinculado, somente com arquivos fictícios.
- DeepSeek-R1 7B: texto, PDF com texto, foto por OCR e áudio transcrito validados com confirmação e deduplicação.
- Modelo local 9B: perfil Ollama `mimo-v2.6:9b-q4_K_M`, identificado pelo servidor como família Qwen3.5, 9.0B, Q4_K_M, sem host remoto. Passou em texto, PDF comum, foto, PDF digitalizado e áudio; também passou no resumo de investimentos com evidência literal.
- Tesseract real: OCR de foto e PDF digitalizado. Whisper base multilíngue real: transcrição em português; FFmpeg real: conversão de OGG.
- Os lançamentos dos testes ficaram em SQLite isolado. Nenhum lançamento fictício foi gravado no PostgreSQL do proprietário.

O modelo 9B foi selecionado na configuração local de IA após os testes. O script
aceita `--model NOME` para comparar outro modelo somente no banco isolado e
`--source text|document|photo|audio` para repetir uma etapa. Os modelos e a
configuração local não são versionados. O recebimento humano no bot atualizado
depende de ativar a nova imagem nos serviços; o teste de transporte não substitui
essa verificação.
