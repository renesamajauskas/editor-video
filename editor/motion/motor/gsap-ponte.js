// Ponte do GSAP para o motor de motion (render determinístico quadro a quadro).
// Script clássico, carregado depois de motor.js. Carrega o GSAP e os plugins oficiais direto de
// node_modules/gsap/dist/ pelo servidor local do render.mjs, registra tudo automaticamente e conecta
// timelines pausadas ao window.seek(t).
//
// Plugins carregados e registrados por padrão:
//   SplitText, DrawSVGPlugin, MorphSVGPlugin, MotionPathPlugin, Flip, CustomEase,
//   ScrambleTextPlugin, TextPlugin
//
// Uso dentro de montar({ modelos: [...] }):
//   camadaGsap({
//     ini: 0,           // segundo (ou ['palavra', perto]) onde t local = 0
//     fim: 6,           // segundo em que a camada some (opcional)
//     cues: [...],      // efeitos sonoros opcionais (mesmo formato do motor.js)
//     montar: ({ gsap, tl, SplitText, DrawSVGPlugin, MorphSVGPlugin, MotionPathPlugin, Flip, CustomEase, raiz, tempo }) => {
//       // construa toda a animação na timeline `tl` (já pausada). Nada roda por relógio.
//       tl.from('.titulo', { y: 40, opacity: 0, duration: 0.6 }, tempo(0.2));
//     },
//   })
//
// Uso direto fora de montar():
//   esperarGsap().then(({ gsap, SplitText, ... }) => { ... })
//
// O render.mjs aguarda `await document.fonts.ready; await window.PRONTO;` antes do primeiro quadro.
// Como cada camadaGsap espera as fontes carregarem antes de chamar `montar`, o SplitText e o Flip
// sempre medem a tipografia final da marca (as fontes do estilo da cena).

(() => {
  const BASE = '/Operacao/marketing/ferramentas/editor-video/editor/node_modules/gsap/dist/';
  const ARQUIVOS = [
    'gsap.min.js',
    'SplitText.min.js',
    'DrawSVGPlugin.min.js',
    'MorphSVGPlugin.min.js',
    'MotionPathPlugin.min.js',
    'Flip.min.js',
    'CustomEase.min.js',
    'ScrambleTextPlugin.min.js',
    'TextPlugin.min.js',
  ];

  // Encadeia qualquer promessa no window.PRONTO sem sobrescrever o que tres.js ou outros módulos colocaram.
  function registrarPronto(promessa) {
    const anterior = window.PRONTO;
    window.PRONTO = anterior ? Promise.all([anterior, promessa]) : promessa;
    return promessa;
  }

  function carregarScript(url) {
    return new Promise((ok, erro) => {
      const s = document.createElement('script');
      s.src = url;
      s.async = false;
      s.onload = () => ok();
      s.onerror = () => erro(new Error('Falha ao carregar GSAP: ' + url));
      document.head.appendChild(s);
    });
  }

  let _carregamento = null;
  function esperarGsap() {
    if (_carregamento) return _carregamento;
    _carregamento = (async () => {
      // Carrega o núcleo primeiro; depois os plugins em sequência previsível.
      await carregarScript(BASE + ARQUIVOS[0]);
      for (const arq of ARQUIVOS.slice(1)) await carregarScript(BASE + arq);

      const plugins = [
        window.SplitText,
        window.DrawSVGPlugin,
        window.MorphSVGPlugin,
        window.MotionPathPlugin,
        window.Flip,
        window.CustomEase,
        window.ScrambleTextPlugin,
        window.TextPlugin,
      ].filter(Boolean);

      window.gsap.registerPlugin(...plugins);
      // Desliga compensação de lag de relógio real: o tempo vem sempre de seek(t).
      window.gsap.ticker.lagSmoothing(0);

      // Curvas prontas alinhadas à referência física do motor (referencia-curvas-e-fisica.md)
      if (window.CustomEase) {
        window.CustomEase.create('curvaEntrada', '0.16, 1, 0.3, 1');       // outExpo
        window.CustomEase.create('curvaPainel', '0.25, 1, 0.5, 1');        // outQuart
        window.CustomEase.create('curvaSaida', '0.32, 0, 0.67, 0');        // inCubic
        window.CustomEase.create('curvaCamera', '0.65, 0, 0.35, 1');       // inOutCubic
        window.CustomEase.create('curvaHeroica', '0.83, 0, 0.17, 1');      // inOutQuint
      }

      return {
        gsap: window.gsap,
        SplitText: window.SplitText,
        DrawSVGPlugin: window.DrawSVGPlugin,
        MorphSVGPlugin: window.MorphSVGPlugin,
        MotionPathPlugin: window.MotionPathPlugin,
        Flip: window.Flip,
        CustomEase: window.CustomEase,
        ScrambleTextPlugin: window.ScrambleTextPlugin,
        TextPlugin: window.TextPlugin,
      };
    })();
    return registrarPronto(_carregamento);
  }

  // Converte segundos, ['palavra', perto] ou objeto palavra { i } para segundos no vídeo.
  function resolverTempo(x) {
    if (typeof x === 'number') return x;
    if (typeof T === 'function') return T(x);
    if (Array.isArray(x) && typeof P === 'function') return P(x[0], x[1]).i;
    if (x && typeof x.i === 'number') return x.i;
    return Number(x) || 0;
  }

  const _timelines = [];

  // Cria um modelo compatível com montar({ modelos: [...] }).
  //   ini:      tempo inicial global (segundos ou ['palavra', perto]). Padrão: 0.
  //   fim:      tempo final global (opcional). Fora de [ini, fim], a camada raiz fica display:none.
  //   raiz:     elemento DOM existente ou seletor; se omitido, cria uma div.cena dentro de #tela.
  //   montar:   função ({ gsap, tl, ..., raiz, tempo }) que popula a timeline pausada `tl`.
  //             `tempo(x)` já devolve o instante relativo a `ini`, aceitando segundos ou ['palavra', perto].
  //   atualizar: função opcional (tLocal, tGlobal) chamada depois de tl.time() para combinar com gestos.js.
  function camadaGsap({
    ini = 0,
    fim = 1e9,
    raiz = null,
    montar,
    atualizar = null,
    cues = [],
    ocultar = [],
    energia = [],
    camera = [],
  } = {}) {
    const tIni = resolverTempo(ini);
    const tFim = fim === 1e9 ? 1e9 : resolverTempo(fim);
    const container = typeof raiz === 'string'
      ? document.querySelector(raiz)
      : (raiz ?? (typeof camadaCena === 'function' ? camadaCena() : document.getElementById('tela')));

    let tl = null;
    const tempo = (x) => Math.max(0, resolverTempo(x) - tIni);

    const pronto = registrarPronto((async () => {
      const api = await esperarGsap();
      if (document.fonts?.ready) await document.fonts.ready;

      tl = api.gsap.timeline({
        paused: true,
        defaults: { ease: 'expo.out', duration: 0.6 },
      });

      if (typeof montar === 'function') {
        await montar({
          ...api,
          tl,
          raiz: container,
          tempo,
          ini: tIni,
          fim: tFim,
        });
      }

      // Garante que o estado inicial (t = 0) esteja resolvido antes do primeiro salto paralelo.
      tl.pause(0, true);
      _timelines.push({ tl, ini: tIni });
    })());

    return {
      pronto,
      raiz: container,
      cues: cues.map((c) => ({ ...c, t: resolverTempo(c.t) })),
      ocultar,
      energia,
      camera,
      seek(t) {
        const visivel = t >= tIni - 1e-4 && t < tFim;
        if (container && container.id !== 'tela') {
          container.style.display = visivel ? '' : 'none';
        }
        if (!visivel || !tl) return;
        const tLocal = Math.max(0, t - tIni);
        tl.time(tLocal, false);
        if (typeof atualizar === 'function') atualizar(tLocal, t);
      },
    };
  }

  // QA automático das timelines GSAP (seções 8 e 13 da referência):
  // confere "mesma curva em tudo", curva linear em movimento principal, overshoot em opacidade/blur e lacunas mortas.
  function checarGsap({ duracao = window.DADOS?.duracao ?? 6, lacunaMax = 1.2, temCameraViva = false } = {}) {
    const avisos = [];
    const curvas = [];
    const intervalos = [];
    const proibidoOvershoot = ['opacity', 'autoAlpha', 'filter', 'color', 'backgroundColor', 'borderColor'];

    for (const { tl, ini } of _timelines) {
      const filhos = tl.getChildren(true, true, false);
      for (const tw of filhos) {
        const dur = tw.duration();
        if (dur <= 0.01) continue;
        const vars = tw.vars ?? {};
        const ease = typeof vars.ease === 'string' ? vars.ease : (vars.ease?.name || 'padrao');
        const chaves = Object.keys(vars);
        const ehOvershoot = /^(back|elastic|bounce)/i.test(ease);
        const temPropMov = chaves.some((k) => ['x', 'y', 'xPercent', 'yPercent', 'scale', 'scaleX', 'scaleY', 'rotation', 'drawSVG', 'morphSVG', 'motionPath'].includes(k));
        const soProibido = chaves.some((k) => proibidoOvershoot.includes(k)) && !temPropMov;

        if (ehOvershoot && soProibido) {
          avisos.push(`GSAP: curva "${ease}" (overshoot) aplicada só em opacidade/cor/filtro aos ${(ini + tw.startTime()).toFixed(2)} s`);
        }
        if (/^(none|linear)$/i.test(ease) && temPropMov && !vars.deriva) {
          avisos.push(`GSAP: curva linear em movimento principal aos ${(ini + tw.startTime()).toFixed(2)} s (use curva física ou marque deriva: true)`);
        }
        if (temPropMov) {
          curvas.push(ease);
          intervalos.push([ini + tw.startTime(), ini + tw.startTime() + dur]);
        }
      }
    }

    if (curvas.length >= 4 && new Set(curvas).size === 1) {
      avisos.push(`GSAP: mesma curva em tudo (${curvas.length} movimentos principais usam "${curvas[0]}"; varie por função)`);
    }

    if (intervalos.length >= 2 && !temCameraViva) {
      intervalos.sort((a, b) => a[0] - b[0]);
      let fimAtual = intervalos[0][1];
      for (let i = 1; i < intervalos.length; i++) {
        const [a, b] = intervalos[i];
        if (a - fimAtual > lacunaMax) {
          avisos.push(`GSAP: lacuna de ${(a - fimAtual).toFixed(2)} s sem movimento (${fimAtual.toFixed(2)} s a ${a.toFixed(2)} s) e sem câmera viva`);
        }
        if (b > fimAtual) fimAtual = b;
      }
      if (duracao - fimAtual > lacunaMax) {
        avisos.push(`GSAP: últimos ${(duracao - fimAtual).toFixed(2)} s sem movimento e sem câmera viva`);
      }
    }

    return avisos;
  }

  // Inicia o carregamento assim que a página inclui o script.
  esperarGsap();

  window.esperarGsap = esperarGsap;
  window.camadaGsap = camadaGsap;
  window.checarGsap = checarGsap;
  if (typeof window._checarAutomatico !== 'function') {
    window._checarAutomatico = () => checarGsap();
  }
})();
