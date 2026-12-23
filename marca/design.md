# Marca: identidade dos vídeos

> **STATUS: PENDENTE_DE_SETUP**
> *A IA preenche este arquivo com a pessoa, seguindo `marca/KIT-DE-MARCA.md`. Enquanto estiver pendente, o editor usa cores e fontes neutras.*

O editor lê este arquivo a cada execução. As cores da seção 2, as fontes da seção 3 e a legenda da seção 4 entram
sozinhas na legenda e nas animações. As outras seções a IA lê antes de propor qualquer peça.
Troque cada `[...]` pela resposta. Campo que não se aplica fica com "não se aplica".

---

## 1. Quem é a marca

- Nome que aparece nos vídeos: [nome]
- Área e o que oferece: [ex.: nutrição esportiva, consultório e acompanhamento online]
- Público: [quem assiste, idade, o que essa pessoa quer]
- Tom em três palavras: [ex.: direto, acolhedor, técnico]
- Assinatura e redes: [@perfil, site, registro profissional se precisar aparecer]
- Chamada padrão no fim dos vídeos: [ex.: "chama no direct", "link na bio"]

## 2. Paleta de cores

As linhas com `--brand-...` são lidas pelo editor. Primária, fundo e texto são obrigatórias.

| Token | Função | Cor | Regra de uso |
|---|---|---|---|
| `--brand-primary` | Cor principal | [#RRGGBB] | Títulos de destaque, elemento principal |
| `--brand-secondary` | Cor de apoio | [#RRGGBB] | Detalhes, selos, tópicos de apoio |
| `--brand-bg` | Fundo | [#RRGGBB] | Fundo das telas animadas |
| `--brand-surface` | Cartões | [#RRGGBB] | Caixas e cartões sobre o fundo |
| `--brand-border` | Bordas | [#RRGGBB] | Traço fino de divisão |
| `--brand-text` | Texto | [#RRGGBB] | Texto principal, com contraste alto |
| `--brand-text-muted` | Texto secundário | [#RRGGBB] | Notas e dados de apoio |
| `--brand-accent` | Destaque | [#RRGGBB] | O ponto que precisa chamar o olho |
| `--brand-caption` | Palavra destacada na legenda (opcional) | [#RRGGBB] | Clara e viva, para ler sobre o vídeo |

## 3. Tipografia

O editor lê os nomes em negrito desta seção. Os arquivos .ttf ou .otf vão em `marca/fontes/`.

- Display (títulos, legenda e textos das animações): **[nome da fonte]**
- Técnica (números, percentuais, horários, dados): **[nome da fonte mono]**
- Ênfase (a palavra destacada na legenda animada): **[nome da fonte, ou "mesma" para usar a display em negrito]**
- Pesos usados: [ex.: 400 no corpo, 700 nos títulos]

## 4. Legendas de vídeo

- legenda-animada: [pilula, palavra, contorno, karaoke, chave ou discreta]
- legenda-simples: [destaque, caixa, palavra, karaoke, revelacao, tarja, palavras-chave ou classica]
- Caixa alta ou normal: [escolha]
- Onde fica na tela: [padrão do formato, ou preferência]

## 5. Logo e elementos

- Arquivos do logo: [em `marca/logo/`: versão clara, escura e só o símbolo]
- Onde o logo aparece: [ex.: só no fecho, nunca no meio do vídeo]
- Ícones: [ex.: traço fino (Lucide)]
- Personagem da marca no cartoon (opcional): [não usa, ou como é: cabelo, roupa, acessório, cor]

## 6. Estilo visual e de movimento

- Fundo: [claro, escuro ou os dois]
- Temperamento padrão do movimento: [sóbrio, firme, vivo ou brincalhão]
- Referências que a pessoa gosta: [links ou prints em `marca/referencias/`, com o que agrada em cada uma]
- O que nunca usar: [ex.: néon, banco de imagem forçado, emoji, efeitos de comédia]

## 7. Som

- Música: [sem música, fundo discreto sob a voz, ou trilha composta]
- Efeitos sonoros: [nenhum, poucos e discretos, ou à vontade]
- Assuntos em que o som fica de fora: [ex.: temas delicados de saúde]

## 8. Texto na tela

- Idioma e jeito de escrever: [ex.: português do Brasil, frases curtas, sem jargão]
- Proibido no texto: [ex.: travessão, emoji, promessa de resultado]
- Palavras e termos da área que precisam aparecer certos: [também vão para `projeto/vocabulario.md`]
