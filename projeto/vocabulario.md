# Vocabulário

Palavras que a transcrição automática costuma errar, com o significado e a forma correta de escrever.
Serve de referência para revisar as transcrições em `transcricoes/`.

## Erros encontrados neste projeto

| Palavra correta | Como a IA transcreveu | Significado |
|---|---|---|
| *(vazio ainda)* | | Preencha conforme aparecerem erros reais nos vídeos deste projeto. |

<!-- CALIBRACAO_AUTO_INICIO -->
## Termos Extraídos do Método do Consultório

- *(Rode `python calibrar-editor-video.py` após preencher `marca/metodo.md` para popular automaticamente).*
<!-- CALIBRACAO_AUTO_FIM -->

## Termos para ficar de olho

Erros prováveis na fala em consultório e redes sociais. Quando um erro acontecer de verdade na transcrição, registre acima na tabela de erros encontrados.

### Tipos de erro mais comuns na transcrição

1. **Uma palavra comum no lugar de termo técnico:** nomes de exames, suplementos, fármacos ou siglas clínicas.
2. **Palavras em inglês ou siglas com grafia variando:** maiúsculas, espaços e hífens (`ChatGPT`, `WhatsApp`, `e-mail`).
3. **Números e unidades escritos por extenso ou abreviados:** decidir um padrão por vídeo (`10 mil` ou `10k`, `50%`, `3 a 5 g`, `às 19h`).
4. **Nomes próprios de profissionais, autores e pacientes fictícios:** conferir sempre que aparecer na fala.

### Exemplos comuns na saúde e no dia a dia

| Palavra correta | Troca provável | Observação |
|---|---|---|
| IA | "ia" (verbo ir), "e a" | Sigla de inteligência artificial; conferir pelo contexto. |
| WhatsApp | "zap", "whats app" | Manter grafia padrão. |
| Reels | "reis", "rios" | Vídeos curtos verticais. |
| Pix | "peixe", "fix" | Pagamento instantâneo. |
| a gente | "agente" | "Agente" apenas para profissão ou substantivo. |
| há / a | troca entre as duas | "Há dois anos" (tempo passado). |
| mas / mais | troca entre as duas | "Mas" (porém) vs "mais" (quantidade). |
| sessão / seção | troca entre as duas | Sessão de atendimento vs seção de documento. |

### Particularidades do modelo de transcrição (Parakeet)

- Não registra hesitações ("ãh", "é...") nem vogais alongadas: elas existem no áudio, não no texto.
- Nos primeiros ~30 s de um vídeo novo, às vezes traduz ou inventa trechos: conferir sempre o início.
- Termos anatômicos, bioquímicos, exames e marcas costumam sair partidos: validar na revisão do texto.
