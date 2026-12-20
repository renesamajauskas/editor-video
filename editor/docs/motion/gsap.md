# GSAP no motor de motion

O motor em `editor/motion/` usa o **GSAP completo**, instalado junto com as outras dependências pelo `verificar.py --instalar` (licença própria do GSAP, sem custo: gsap.com/standard-license), através da ponte `motor/gsap-ponte.js`, rodando em modo 100% determinístico quadro a quadro, sem depender do relógio real do computador.

Ele **não substitui** `gestos.js` nem `tres.js`: os três trabalham juntos na mesma cena. Use `gestos.js` para câmera viva (`cameraMundo`), temperamentos, física de impacto (`pancada`) e estica-e-achata; use **GSAP** quando a cena pedir efeitos visuais mais ricos.

## Plugins carregados automaticamente

Ao incluir `<script src="/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/gsap-ponte.js"></script>` depois de `motor.js`, a ponte carrega e registra automaticamente:

| Plugin | Para que serve na prática |
|---|---|
| `SplitText` | Quebrar frases por linha, palavra ou letra com máscara limpa (texto surgindo de trás de uma linha invisível). |
| `DrawSVGPlugin` | Desenhar linhas, gráficos, setas, contornos e assinaturas traço por traço no ritmo da fala. |
| `MorphSVGPlugin` | Transformar um ícone ou forma vetorial em outra suavemente (ex.: relógio virando check). |
| `MotionPathPlugin` | Fazer um elemento (bolinha, destaque, ícone) percorrer exatamente uma curva ou caminho desenhado. |
| `Flip` | Reorganizar layouts com fluidez (ex.: um cartão pequeno se expandir para destaque em largura total enquanto os outros se reposicionam). |
| `CustomEase` | Curvas personalizadas; a ponte já registra `curvaEntrada`, `curvaPainel`, `curvaSaida`, `curvaCamera` e `curvaHeroica` alinhadas a `referencia-curvas-e-fisica.md`. |
| `ScrambleTextPlugin` e `TextPlugin` | Troca e revelação animada de textos e rótulos técnicos. |

## Como usar numa cena

Use `camadaGsap(...)` dentro de `montar({ modelos: [...] })`:

```html
<script src="/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/motor.js"></script>
<script src="/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/gestos.js"></script>
<script src="/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/gsap-ponte.js"></script>
<script>
  montar({
    modelos: [
      camadaGsap({
        ini: 0,
        fim: 6,
        cues: [{ t: 1.5, tipo: 'nota_sobe', f: notaMusical(7), vol: 0.6 }],
        montar({ gsap, tl, SplitText, MorphSVGPlugin, Flip, tempo }) {
          const split = SplitText.create('#titulo', { type: 'lines,words', mask: 'lines' });
          tl.from(split.words, { yPercent: 115, opacity: 0, stagger: 0.06, ease: 'curvaEntrada' }, tempo(0.15));
          tl.to('#curva', { drawSVG: '100%', duration: 1.5, ease: 'power2.inOut' }, tempo(1.2));
        },
      }),
    ],
  });
</script>
```

Para sincronizar com a fala de um vídeo gravado, passe `tempo(['palavra', 4.2])` ou `ini: ['palavra', 4.2]`. Para vídeo só de animação, use `compasso(n)` ou `naBatida(t)`.

## Regras para render paralelo sem bugs

1. **Tudo vai na timeline `tl` recebida em `montar`:** ela já nasce pausada e é controlada exclusivamente por `window.seek(t)`. Nunca dispare `gsap.to(...)` solto fora de `tl`.
2. **Fontes prontas antes do `SplitText`:** a `camadaGsap` espera `document.fonts.ready` e encadeia na `window.PRONTO`, então o `SplitText` sempre mede a fonte do estilo da cena antes do primeiro quadro.
3. **Flip sem conflito:** capture `Flip.getState(itens)` antes de trocar a classe do layout, crie `Flip.from(estado, { paused: true, simple: true, scale: false })`, chame `animFlip.progress(0)` para fixar o estado inicial e adicione com `tl.add(animFlip.play(), instante)`. Se quiser animar a entrada do grupo antes do Flip, anime o contêiner pai (nunca dispute `x`/`y` dos mesmos elementos com o Flip).
4. **Cores da marca:** nunca escreva cores fixas no JS ou CSS. Leia com `cor('destaque')`, `cor('tinta')`, `cor('borda')` e `color-mix(...)`.

## Exemplo pronto

Veja e renderize `editor/motion/exemplos/gsap/cena.html` para ver os 5 plugins principais rodando juntos com câmera viva (`gestos.js`) e efeitos sonoros (`sfx.mjs`).
